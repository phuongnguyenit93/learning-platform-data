# First Compose App

## Adding a Second Service and Connecting by Service Name

When an application has only one container, we typically access it via a port published on the host machine. Real-world applications, however, are rarely a single process: a web API may need Redis to count visits, PostgreSQL to store data, or a message broker to dispatch tasks. **Docker Compose** lets you declare each component as a **service** and lets containers communicate over a network managed by Compose.

In the **DEVOPS_DOCKER_COMPOSE** module, we learn how to declare and operate multi-container applications using services, networks, volumes, environment variables, and healthchecks—gradually building a reproducible development/integration testing stack while handling dependencies, secrets, persistent data, and operational errors. This lesson focuses on the foundational skill: **adding a second service and calling it by service name**, without guessing container IP addresses.

### Learning Objectives

After completing this lesson, learners can:

1. Create a Compose stack with two services: a web application and Redis.
2. Understand why web connects to **redis:6379** on the Compose network instead of **localhost:6379**.
3. Distinguish **service name**, **container name**, **container port**, and **host-published port**.
4. Start the stack based on a healthcheck condition; verify connectivity via an HTTP endpoint and commands run inside the container.
5. Diagnose DNS errors, wrong hostnames, unready services, or mismatched networks.

### 1. From One Service to a Two-Service Application

Suppose the web API needs to record a request counter. If the counter is kept in the web process's own memory, the data is tied to the web process's lifecycle. We can offload counting to Redis. This requires **two independent processes**, each running in its own container:

| Service | Responsibility | Port Inside Container | Published to Host? |
|---|---|---|---|
| **web** | Receives HTTP requests; calls Redis to increment and read the counter | TCP **8000** | Yes: **127.0.0.1:8000** |
| **redis** | Provides key-value storage for web | TCP **6379** | No; only web accesses it over the Compose network |

~~~mermaid
flowchart LR
    Client["Browser/curl on host machine"] -->|"127.0.0.1:8000"| Web
    subgraph Net["Compose network app_net"]
        Web["Service web: port 8000"] -->|"redis:6379"| Redis["Service redis: port 6379"]
    end
~~~

There are two completely different addressing perspectives:

- From the **host machine**, we call **http://127.0.0.1:8000** because Compose publishes the web service's port.
- From the **web container**, we call **redis:6379**. Docker provides service-name resolution on the shared network; the Redis container's actual IP address can change when the container is recreated.
- From the **web container**, **localhost** or **127.0.0.1** refers to the web container itself. It does not represent Redis or the host machine.
- From the **host machine**, the name **redis** is normally not resolved by Docker DNS. Service DNS is a feature for containers attached to the corresponding network.

Thanks to this, web does not need to know Redis's IP, and Redis does not need to publish port 6379 to the host to serve web.

### 2. Prerequisites

You need a running Docker Engine, **Docker Compose v2** (`docker compose` command), a text editor, permission to create directories, internet connectivity to pull images on the first run, and an available TCP port **8000** on the host. On Windows/macOS you can use Docker Desktop; on Linux you need Docker Engine and the Compose plugin.

Quick check:

~~~bash
docker version
docker compose version
docker info
~~~

If the CLI cannot connect to the daemon, resolve the Docker Engine issue before continuing. This lab uses **Flask** in a Python image for the web API and the **Redis 7** image for the second service. These versions are chosen for technical illustration and can be updated later according to your project's image and library policies.

### 3. Create the Project Structure

Create a new directory named **two-service-lab** with this structure:

~~~text
two-service-lab/
├── compose.yaml
└── web/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
~~~

Run all Compose commands below **inside the two-service-lab directory** (where **compose.yaml** resides). This is a standalone lab project; no Dockerfile is needed for Redis because the Redis service uses a published image.

### 4. Write the Web Service

Create **web/requirements.txt**:

~~~text
Flask==3.1.1
redis==6.2.0
~~~

Flask handles HTTP; the **redis** package is the Python client library for communicating with Redis over TCP.

Create **web/app.py**:

~~~python
import os

from flask import Flask, jsonify
from redis import Redis
from redis.exceptions import RedisError

app = Flask(__name__)

redis_host = os.environ.get("REDIS_HOST", "redis")
redis_port = int(os.environ.get("REDIS_PORT", "6379"))

client = Redis(
    host=redis_host,
    port=redis_port,
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


@app.get("/")
def index():
    try:
        visits = client.incr("page_visits")
    except RedisError:
        app.logger.exception("Khong the ket noi Redis")
        return jsonify(error="Redis chua san sang"), 503

    return jsonify(
        message="Web da ket noi Redis",
        redis_host=redis_host,
        visits=visits,
    )


@app.get("/health")
def health():
    try:
        client.ping()
    except RedisError:
        return jsonify(status="unhealthy"), 503
    return jsonify(status="ok"), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
~~~

Processing flow explanation:

1. On startup, web reads **REDIS_HOST** and **REDIS_PORT** from environment variables. The expected connection target is **redis:6379**.
2. Each **GET /** request runs **INCR page_visits** in Redis. Redis returns the incremented integer.
3. **GET /health** calls **PING** to check whether web can actually communicate with Redis.
4. If Redis loses connectivity, the API returns **HTTP 503** instead of letting the connection error crash the HTTP response flow.

Running **app.run** with Flask's built-in server is only suitable for development practice. When deploying real systems, use a production HTTP server and add proper monitoring, authentication, resource limits, and retry mechanisms.

Create **web/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

EXPOSE 8000
CMD ["python", "app.py"]
~~~

The **EXPOSE 8000** instruction documents the port the application listens on inside the image; it **does not automatically publish** that port to the host. Port publishing is declared separately in Compose.

### 5. Declare the Second Service in Compose

Create **compose.yaml** at the project root:

~~~yaml
name: two-service-lab

services:
  web:
    build:
      context: ./web
    ports:
      - "127.0.0.1:8000:8000"
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    networks:
      - app_net
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

  redis:
    image: redis:7-alpine
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

networks:
  app_net:
~~~

Key fields and their practical meaning:

| Configuration | Practical Meaning |
|---|---|
| **services.web** and **services.redis** | Declares two services with independent lifecycles in the same project |
| **build.context: ./web** | Docker builds the web image from the Dockerfile inside the web directory |
| **image: redis:7-alpine** | Runs Redis from an existing image; no need to write a custom Dockerfile |
| **networks: [app_net]** | Both join the same network; they can reach each other by service name |
| **REDIS_HOST: redis** | Web calls Redis using the hostname that matches the **redis service name** |
| **REDIS_PORT: "6379"** | The port Redis listens on **inside the Redis container** |
| **ports: 127.0.0.1:8000:8000** | Publishes only web to port 8000 on the host's loopback interface |
| **depends_on + service_healthy** | Compose waits for Redis to pass its healthcheck before starting web |
| **healthcheck** | Evaluates readiness status according to the defined check |

**Why is there no `ports` section on Redis?** Because communication between **web** and **redis** happens over **app_net**. When web opens a TCP connection to **redis:6379**, it uses the port inside the Redis container; no host port is involved. Adding **6379:6379** to Redis would expose an extra access surface on the host, which is not required for web to connect. Redis in this example has no authentication enabled and is intended only for a local lab; it should not be used as-is to serve untrusted traffic.

**Why not use a fixed IP?** Compose creates and replaces containers when needed. When the Redis container is recreated, its IP may differ; Docker DNS continues resolving the name **redis** to the current address on the shared network. Clients holding old TCP connections still need to reconnect after Redis is replaced.

**Why not declare `container_name`?** Compose already provides service names for discovery. Manually setting container names is unnecessary for this lesson, can cause name conflicts across projects, and blocks some service-scaling options.

### 6. Start Up and Confirm Both Services Work

First, check the YAML and the service names Compose sees:

~~~bash
docker compose config --quiet
docker compose config --services
~~~

The second command must list **web** and **redis**. **config --quiet** validates the configuration, but cannot prove actual network connectivity works.

Proceed to build and start the entire stack:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=40 web redis
~~~

On the first run, Docker needs to pull the Python/Redis images and install Python libraries. Once healthchecks succeed, **docker compose ps** shows both services running; once Docker collects enough healthcheck results, their status becomes **healthy**.

From the host machine, test calling the web API:

~~~bash
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/health
~~~

On Windows PowerShell, use **curl.exe** if **curl** is aliased to another command. Two consecutive **/** requests, with no other traffic in between, return output like:

~~~json
{"message":"Web da ket noi Redis","redis_host":"redis","visits":1}
{"message":"Web da ket noi Redis","redis_host":"redis","visits":2}
~~~

The **/health** endpoint returns **{"status":"ok"}**. The incrementing counter proves web sent commands to Redis rather than incrementing an in-memory variable inside web.

If the API does not respond immediately, run **docker compose ps** and **docker compose logs --tail=60 web redis**. Redis must start and pass its healthcheck before web starts; web's healthcheck also runs periodically, so transitioning to **healthy** can lag behind when web starts listening on its port.

### 7. Verify DNS and TCP from Inside Containers

Testing from the host via HTTP verifies the full path. To inspect internal connectivity, run **exec** inside the web service:

~~~bash
docker compose exec web python -c "import os; print(os.environ['REDIS_HOST'])"
docker compose exec web python -c "import socket; print(socket.gethostbyname('redis'))"
docker compose exec web python -c "import redis; print(redis.Redis(host='redis', port=6379).ping())"
docker compose exec redis redis-cli ping
~~~

Expected outputs in order:

1. The line **redis**: the environment variable was passed properly into the web container.
2. An internal IP address: DNS on the Compose network resolves the service name **redis**. Do not hardcode this IP in configuration.
3. **True**: the Python client opened a TCP connection and sent **PING** successfully.
4. **PONG**: Redis responds from inside its own container.

To inspect the network, you can run:

~~~bash
docker network ls
docker network inspect two-service-lab_app_net
~~~

With the project name in this example, Compose typically creates a network named **two-service-lab_app_net**. If the project name was overridden via the **-p** flag or related environment variables, the actual resource name may differ. Get the name from **docker network ls** and inspect that network.

An intentional test demonstrating the difference between service hostname and localhost:

~~~bash
docker compose exec web python -c "import redis; print(redis.Redis(host='localhost', port=6379, socket_connect_timeout=2).ping())"
~~~

The last command **is expected to fail** with a connection error because Redis is not running inside the web container itself. The test does not change the project configuration. From any container, **localhost** always refers to the container running that command.

### 8. Startup Order Is Not Resilience

When declaring only a start-first dependency, web may be initialized when Redis is merely **running** but not yet serving connections. In this example:

~~~yaml
depends_on:
  redis:
    condition: service_healthy
~~~

Compose waits for the **redis-cli ping** healthcheck to succeed before creating web. This solves **startup-time dependency ordering**, not continuous future availability of Redis.

Observe what happens when a running Redis container is stopped:

~~~bash
docker compose stop redis
docker compose ps
curl -i http://127.0.0.1:8000/
curl -i http://127.0.0.1:8000/health
~~~

Web can still accept HTTP requests, but it returns **503 Service Unavailable** because the client cannot reach Redis. After several healthcheck cycles, web may transition to **unhealthy**. Compose does not automatically restart web or replay failed requests simply because Redis stopped.

Restore Redis:

~~~bash
docker compose start redis
docker compose ps
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/
~~~

Once Redis is ready, web's client can open new connections and subsequent requests succeed again. If you call too early, check Redis status and retry. In real applications, design timeouts, bounded retries, backoff, and clear error responses for callers; do not treat **depends_on** as a cure-all for runtime failures.

### 9. Common Misconfiguration Scenarios

| Symptom | Possible Cause | Inspection and Fix |
|---|---|---|
| Web returns 503; logs show connection errors to **localhost:6379** | Using localhost inside the web container | Set **REDIS_HOST: redis**, reapply configuration with **docker compose up -d** |
| Error **Name or service not known** | Wrong service name; two services not on the same network | Match **REDIS_HOST** to the **services.redis** key; inspect **networks** and DNS |
| Error **Connection refused** to redis:6379 | Redis not ready yet, stopped, or wrong port | **docker compose ps**, **docker compose logs redis**, check healthcheck and port 6379 |
| Web fails to start due to dependency failed | Redis did not meet the **service_healthy** condition | Read Redis logs and healthcheck output before modifying web |
| Error **port is already allocated** | Host already uses port 8000 | Change the left-side port to **127.0.0.1:8001:8000**, then access host via 8001 |
| Host cannot connect to **redis:6379** | Docker DNS only works inside container networks; Redis does not publish a port | Use **docker compose exec** to test from a container; only publish Redis if controlled access is required |
| Web runs old source code | App was COPYed into the image; image has not been rebuilt | Run **docker compose up -d --build web** |
| Web is running but reports **unhealthy** | Healthcheck calling **/health** sees Redis error or endpoint unresponsive | Inspect **docker compose logs web redis** and call **/health** |

**A systematic troubleshooting order should go:** validate **docker compose config** → inspect **docker compose ps** → read **docker compose logs** → check DNS via **socket.gethostbyname('redis')** → test connectivity with **PING** from web → call the HTTP endpoint from the host. This separates config errors, name-resolution errors, TCP connection errors, and application-logic errors.

### 10. Extending Further and Known Limitations

Two services can now communicate by service name; that is the core of this lesson. When expanding into a serious development or integration testing stack, keep in mind:

- **Network:** two services must share at least one common network for web to call **redis**. Declaring **app_net** explicitly helps learners see the network boundary. If no network is declared, Compose creates a shared default network for the project's services automatically.
- **Volume:** Redis in this lab does not yet declare a named volume or separate persistence setup. Therefore, **do not rely on the lab's counter as data to be preserved** after containers are replaced or removed. To retain Redis data long-term, configure appropriate persistence (e.g., AOF/RDB), mount a volume on the data directory, and test restores.
- **Environment variables:** **REDIS_HOST** and **REDIS_PORT** are web's connection settings. If you rename the **redis** service to **cache**, update both the name under **depends_on** and the **REDIS_HOST: cache** value.
- **Secrets:** this lab intentionally omits passwords to focus on internal DNS. Systems using Redis outside a lab must evaluate authentication, access control, connection encryption, and proper secrets management; do not hardcode credentials in images or Git.
- **Healthcheck:** **redis-cli ping** shows Redis answers commands; the web **/health** endpoint additionally checks the Redis dependency. Depending on the application, you may need separate liveness and readiness checks.
- **Reproducibility:** sharing **compose.yaml**, the Dockerfile, and source code rebuilds the topology/services; for stricter reproducibility, pin image versions by digest, lock dependency versions, and provide deterministic test data.

When finished with the lab, run:

~~~bash
docker compose down
~~~

This stops and removes containers and networks created by Compose for the project. This lab declared no named volumes, so **down -v** is unnecessary; in projects with persistent data, the **-v** option can delete volumes and associated data.

### 11. Self-Check Exercises

**Exercise A – Verify DNS.** Run **docker compose config --services**, use **docker compose exec web** to print **REDIS_HOST**, and resolve **redis** to an IP. Explain why the IP can change while web's config keeps using **redis**.

**Exercise B – Distinguish Host vs. Container.** Explain the meaning of these three addresses:

| Address | Used From Where? | Expected Result |
|---|---|---|
| **http://127.0.0.1:8000/** | Host machine | Calls web through its published port |
| **redis:6379** | Web container on **app_net** | Connects to internal Redis |
| **localhost:6379** | Web container | Cannot connect to Redis in this lab |

**Exercise C – Induce a Controlled Failure.** Try changing web's **REDIS_HOST** to **localhost**, re-run **docker compose up -d**, observe HTTP 503 and logs, then restore **REDIS_HOST: redis** and run again. Explain why the failure is not caused by Redis not publishing a port.

**Exercise D – Dependency Loss at Runtime.** Stop Redis with **docker compose stop redis**, check **/health**, start Redis again, and confirm web recovers. Distinguish the role of **depends_on** during startup from error handling inside the application.

**Completion criteria:** both services run on the same network; web connects successfully using **redis:6379**; the counter increments across HTTP requests; learners demonstrate DNS working from inside web, explain localhost/ports, and diagnose an intentional connection failure.

Once you master adding a second service and connecting by service name, you have the foundation to keep expanding Compose with databases, workers, volumes, secrets, and reproducible multi-container integration tests.
