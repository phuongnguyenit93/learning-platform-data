# Setting Up the Development Environment and Running Redis with Docker

In **Installation and Configuration**, a quick way to learn Redis is to run a Redis server in Docker, connect using `redis-cli`, and experiment with keys, Strings, Hashes, Sets, Sorted Sets, Streams, and TTL. This approach lets you build a consistent environment across Windows, macOS, and Linux without installing Redis directly onto the developer machine's operating system.

This lesson walks through two ways to launch **standalone Redis for a development environment**: using `docker run` for quick trials and using **Docker Compose** for a repeatable configuration, persistent data volume, and status checks. The examples intentionally bind the Redis port to `127.0.0.1` on the development machine. Sections on transactions, persistence, replication, Redis Cluster, and Java clients can use this same environment as a foundation.

> **Scope:** This is a local learning and development environment running a single Redis instance. Docker Compose does not automatically turn this instance into a Redis Cluster or a system with failover. Redis uses its own protocol (RESP), not HTTP, so do not test it by opening `http://localhost:6379` in a browser.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Verify that Docker Engine/Docker Desktop and the Docker Compose command are ready.
2. Pull a Redis image with a specific tag, run a Redis container, and access it with `redis-cli`.
3. Understand the difference between an **image**, **container**, **port mapping**, **volume**, and **Compose service**.
4. Write a `compose.yaml` file to run Redis with AOF, a health check, and a named volume.
5. Connect applications on the host and applications on the same Compose network to Redis using the correct host/port.
6. Stop, restart, inspect logs, and verify that data remains after recreating the container.
7. Troubleshoot common errors: Docker daemon not running, port conflicts, confusing `localhost`, Redis not ready yet, and data loss caused by deleting volumes.

## 2. Development Environment Architecture

```mermaid
flowchart LR
    Host["Development machine<br/>Windows / macOS / Linux"]
    subgraph Docker["Docker Engine"]
        Redis["Redis container<br/>redis-server :6379"]
        Volume[("Named volume<br/>/data")]
        Redis <--> Volume
    end
    App["Java app on host<br/>redis://127.0.0.1:6379"] -->|"Port mapping 127.0.0.1:6379"| Redis
    CLI["redis-cli via docker exec"] --> Redis
```

Terminology in the diagram:

| Component | Meaning in This Lesson |
| --- | --- |
| **Image** | Package used to create containers, e.g., `redis:7.4-alpine`. A tagged image identifies the chosen version line. |
| **Container** | A running instance of an image; here it hosts the `redis-server` process. |
| **Host** | The OS machine running Docker Desktop/Engine and your development tools. |
| **Container port** | Redis listens on port `6379` inside the container. |
| **Published host port** | Docker maps a host port to the Redis port inside the container; e.g., `127.0.0.1:6379:6379`. |
| **Volume** | Storage area managed by Docker; can survive after the container is removed. |
| **Compose service** | A service declaration in `compose.yaml` so Docker creates/runs containers, networks, and volumes per configuration. |

The same image can create multiple Redis containers, though each container needs an appropriate name, host port, and resources. Data in Redis RAM does not automatically persist forever if the container is lost; to recover after stopping/recreating, you need a **Redis persistence mechanism** combined with a **file storage location backed by a volume**.

## 3. Preparing Docker and Checking Prerequisites

Install an option appropriate for your operating system:

- **Windows/macOS:** Docker Desktop with bundled Docker Engine and Docker Compose. On Windows, use Linux containers mode; Docker Desktop may require WSL 2 or a suitable virtualization backend.
- **Linux:** Docker Engine and the **Docker Compose plugin**. The account running commands must have permission to use the Docker daemon.
- **All operating systems:** A terminal such as PowerShell, Terminal, or a Linux shell; network access to the registry is required to pull the image the first time.

Open a terminal and run:

```bash
docker --version
docker compose version
docker info
```

Passing criteria:

- `docker --version` shows that the Docker CLI is present.
- `docker compose version` returns the Compose plugin version (distinct from the legacy `docker-compose` command).
- `docker info` retrieves information from the **Docker daemon** without reporting an engine connection error.

If `docker info` reports `Cannot connect to the Docker daemon`, start Docker Desktop/Engine and confirm the Docker context is set to Linux containers. If you encounter permission errors on Linux, check Docker daemon access permissions according to your environment's administration guidelines; this permission is equivalent to very high-level privileges on the host, so do not grant it indiscriminately to every account.

**Initial resources:** A small Redis instance for practice generally does not require heavy resources, but the machine must still have enough RAM for Docker, your Java IDE, and other services. Setting memory limits should be based on actual load; do not extrapolate production settings from a small lab test.

## 4. Selecting the Redis Image and Checking the Version

Examples in this lesson use the illustrative tag `redis:7.4-alpine` from the Redis image on Docker Hub. Use the same tag across all commands below so results stay consistent:

```bash
docker pull redis:7.4-alpine
docker image ls redis
```

A tag with a specific version reduces unexpected changes compared to `redis:latest`. However, **tags can still be updated to release patches**; if a team needs exact bit-for-bit image reproducibility, pin the **image digest** in tested configurations. When learning with another Redis version, update the tag, verify the image is available, and cross-check features for that version.

To inspect the Redis server information packaged in the image without running a long-lived instance:

```bash
docker run --rm redis:7.4-alpine redis-server --version
```

Depending on the tag, Redis may differ in features, configuration options, licensing, and persistence format. The basic commands `PING`, `GET`, `SET`, `HSET`, `SADD`, `ZADD`, and `XADD` used in this lesson belong to the foundational command set.

## 5. Method 1 — Running Redis Quickly with `docker run`

### 5.1. Starting the Container

```bash
docker run --name redis-dev -d -p 127.0.0.1:6379:6379 redis:7.4-alpine
```

Explanation:

- `--name redis-dev`: names the container for easier management.
- `-d`: runs the container in detached (background) mode.
- `-p 127.0.0.1:6379:6379`: publishes host port **6379 only on the loopback address** and forwards it to port **6379 inside the container**.
- `redis:7.4-alpine`: uses the selected image.

Do not write `-p 6379:6379` when access is only needed from the development machine itself: on some configurations, that can expose the port on all host network interfaces. Restricting host binding is a simple risk-reduction layer for a local environment, not a replacement for access control when using Redis on a shared network.

If `docker run` returns a container ID with no errors, run:

```bash
docker ps
docker logs --tail 30 redis-dev
docker exec redis-dev redis-cli PING
```

Expected output:

```text
PONG
```

Here `PING` is executed **inside the container** via `docker exec`, so `redis-cli` does not need to be installed on the host. `docker ps` displays the running container and port mapping, while `docker logs` helps catch Redis startup errors.

### 5.2. Opening Redis CLI and Interacting Directly

To use the interactive prompt:

```bash
docker exec -it redis-dev redis-cli
```

In the `redis-cli` prompt that appears, try these commands:

```redis
PING
SET greeting "Xin chao Redis"
GET greeting
SET cache:product:9 "keyboard" EX 120
TTL cache:product:9
HSET user:42 name "Linh" tier "gold"
HGET user:42 name
SADD users:online 42 81 42
SCARD users:online
ZADD leaderboard:weekly 100 user:42 120 user:81
ZRANGE leaderboard:weekly 0 -1 WITHSCORES
XADD stream:orders * order_id o1001 event created
XRANGE stream:orders - +
TYPE user:42
DBSIZE
```

Quick explanation:

- `SET`/`GET` manipulate String values; `EX 120` sets a **120-second** TTL, so `TTL` changes over time.
- `HSET`/`HGET` store and retrieve fields in a Hash.
- `SADD` does not insert duplicate members; `SCARD` returns the number of unique elements.
- `ZADD` records scores for a Sorted Set; `ZRANGE ... WITHSCORES` returns members with scores in ascending order when `REV` is omitted.
- `XADD` appends an entry to a Stream, `XRANGE` reads entries; `*` asks Redis to generate an ID.
- `TYPE` returns the key's data type, and `DBSIZE` returns the number of keys in the selected database.

After testing, enter `QUIT` to exit. In interactive mode, quotes around strings help Redis CLI distinguish arguments containing spaces; if running `XADD` directly from a shell rather than the interactive CLI, put `*` in quotes so the shell does not expand it as a wildcard.

### 5.3. Accessing Redis from the Host

If the host has `redis-cli` installed, try:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
```

A Java application running **on the host** also uses address `127.0.0.1:6379` or URL `redis://127.0.0.1:6379`. Running `docker exec ... PING` proves Redis works inside the container; testing from the host additionally confirms **port mapping** and network connectivity.

A typical Redis URL looks like:

```text
redis://<host>:<port>
```

Redis uses TCP/RESP and does not have HTTP paths such as `/api/cache`. Username, password, or TLS details only need to be configured additionally when the actual Redis server enables those mechanisms.

### 5.4. Stopping, Starting, and Cleaning Up the Test Container

```bash
docker stop redis-dev
docker start redis-dev
docker exec redis-dev redis-cli PING
```

`docker stop` stops the Redis process gracefully; `docker start` restarts the **same container**. With the `docker run` configuration above, Redis uses the image/Redis default persistence settings and writes files into the container filesystem if applicable. Do not treat that filesystem as long-term storage: **deleting and recreating the container does not guarantee retaining old data**.

When you finish Method 1 and want to switch to Compose in Method 2, free the container name and host port with:

```bash
docker stop redis-dev
docker rm redis-dev
```

These two commands remove the **quick-test container** to avoid a port `6379` conflict. If you are holding data you need, back it up or export it before deleting; the Compose section below will create a dedicated **named volume** for longer-lived practice data.

## 6. Method 2 — Running with Docker Compose and Persisting Data

Compose is well suited when you want a configuration you can commit to a learning repository or share across a team. Instead of remembering a string of `docker run` flags, you declare the service, network, port, volume, and health check in one file.

### 6.1. Creating the Directory Structure

Create a directory for the lab, for example:

```text
redis-lab/
└── compose.yaml
```

Contents of `compose.yaml`:

```yaml
services:
  redis:
    image: redis:7.4-alpine
    ports:
      - "127.0.0.1:6379:6379"
    volumes:
      - redis_dev_data:/data
    command:
      - redis-server
      - --appendonly
      - "yes"
      - --appendfsync
      - everysec
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

volumes:
  redis_dev_data:
```

Meaning of key configuration entries:

| Component | Role |
| --- | --- |
| `services.redis` | The Redis service; Compose uses the name `redis` to identify the service on the Compose network. |
| `image` | Pulls the Redis image for the selected tag. |
| `ports` | Allows applications on the host to connect to Redis via `127.0.0.1:6379`. |
| `volumes: redis_dev_data:/data` | Mounts the named volume at `/data`, where Redis stores persistence files per the example configuration. |
| `command` | Runs `redis-server` and enables AOF with the `appendfsync everysec` policy. |
| `healthcheck` | Periodically calls `redis-cli ping` inside the container to report whether Redis is responding. |
| `volumes.redis_dev_data` | Declares a Docker-managed named volume, reused when Compose recreates the container. |

**AOF (Append Only File)** logs the changes needed to recover data. `appendfsync everysec` aims to sync to disk roughly once per second; this is not a guarantee that every command that just returned success has already been fsynced. Redis also has RDB snapshots, and exact options depend on version/configuration. The volume preserves **persistence files**, while AOF/RDB determines whether anything useful is written there for recovery.

### 6.2. Starting and Verifying

Open a terminal in the directory containing `compose.yaml` and run:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail 30 redis
docker compose exec redis redis-cli PING
```

- `docker compose config` validates and renders the resolved Compose configuration.
- `docker compose up -d` creates networks, volumes, and containers as needed, then runs in the background.
- `docker compose ps` displays service status, ports, and health.
- `docker compose logs --tail 30 redis` views the Redis service logs.
- `docker compose exec redis redis-cli PING` sends `PING` from inside the running container.

If the health check does not switch to `healthy` immediately on startup, check the logs and retry after Redis finishes starting. A `PING` health check only confirms Redis answers commands at check time; it does not guarantee the system meets all operational, data-safety, or business-readiness requirements.

### 6.3. Verifying Data Survives Container Recreation

Run in the Compose directory:

```bash
docker compose exec redis redis-cli SET demo:persist "hello" 
docker compose exec redis redis-cli GET demo:persist
docker compose down
docker compose up -d
docker compose exec redis redis-cli GET demo:persist
```

The `GET` result after restarting is **expected** to be `"hello"` when Redis shuts down cleanly, data has been persisted appropriately, and the named volume still exists.

Keep the two distinct layers clear:

1. **Redis persistence:** Redis writes data to AOF/RDB as configured.
2. **Docker volume:** Docker keeps those files when the container is recreated.

`docker compose down` removes the project's containers and networks by default while **preserving declared named volumes**. Therefore, the next `up` can mount the same volume so Redis reloads the data. Conversely, when using:

```bash
# Only run if you intentionally want to wipe lab data.
docker compose down --volumes
```

Compose deletes the project's named volumes as well and **loses the Redis data stored in those volumes** if there is no copy elsewhere. This is a lab-reset command, not a normal stop command.

### 6.4. Viewing Logs and Monitoring Resources

```bash
docker compose logs -f redis
docker compose stats redis
docker compose exec redis redis-cli INFO memory
docker compose exec redis redis-cli INFO persistence
docker compose exec redis redis-cli INFO server
```

`logs -f` streams logs until you stop watching with `Ctrl+C`. `INFO memory` reflects Redis memory usage, `INFO persistence` reports persistence status, and `INFO server` shows the running Redis version. `docker compose stats` shows container-level resource usage. Combine both metric sources to understand the instance's RAM/CPU load.

## 7. Connecting a Java Application: Host and Container Use Different Addresses

The address to connect to Redis depends on **where the Java application is running**.

| Where Is the Java Application Running? | Redis Host | Redis Port | Typical URL |
| --- | --- | --- | --- |
| Directly on the development machine | `127.0.0.1` or `localhost` | `6379` (host port) | `redis://127.0.0.1:6379` |
| In another service **on the same Compose network** | `redis` | `6379` (container port) | `redis://redis:6379` |
| In a container **on a different Compose network** | Cannot default to `redis` | Depends on network configuration | Must attach both services to an appropriate network or configure an explicit endpoint |

**Common mistake:** Java runs inside a container and uses `localhost:6379`. In that case `localhost` refers to the **Java container itself**, not the Redis container. On a Compose network, the Redis service is resolved by the name `redis` via Docker's internal DNS.

### 7.1. Java Client Example with Lettuce

Lettuce is a common Redis client in the Java ecosystem. Once a project has a compatible `lettuce-core` dependency, you can use the minimal example below:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisLocalCheck {
    public static void main(String[] args) {
        String redisUrl = System.getenv().getOrDefault(
            "REDIS_URL", "redis://127.0.0.1:6379"
        );

        RedisClient client = RedisClient.create(redisUrl);
        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            RedisCommands<String, String> commands = conn.sync();
            commands.setex("demo:java:message", 60, "Redis is ready");
            System.out.println(commands.get("demo:java:message"));
        } finally {
            client.shutdown();
        }
    }
}
```

Run Java on the host with the default URL or set the `REDIS_URL` environment variable before starting the application. If both Java and Redis run in the same Compose project, set `REDIS_URL=redis://redis:6379` for the Java service. Specific libraries, connection/pool management, retries, serialization, and Spring Boot configuration are covered in depth in the Java client section; at the installation step, first verify the correct host/port.

### 7.2. Example of Two Services in Compose

The snippet below only illustrates how a Java service would reference Redis; it is **not a complete runnable Compose file** without your project's Java image:

```yaml
services:
  app:
    # image or build must point to the actual Java application
    environment:
      REDIS_URL: redis://redis:6379
    depends_on:
      redis:
        condition: service_healthy

  redis:
    # Declare image, ports, volumes, and healthcheck as in the previous section
```

`depends_on: condition: service_healthy` instructs Compose to wait for Redis's healthcheck to succeed before starting dependents as supported by your Compose version. It **does not guarantee** Redis will remain available throughout the application's lifecycle. The Java client must still handle connection errors, timeouts, and retries appropriately.

## 8. Configuring Redis in a Docker Environment

### 8.1. Configuring via `redis-server` Arguments

The Compose file in section 6 used:

```yaml
command:
  - redis-server
  - --appendonly
  - "yes"
  - --appendfsync
  - everysec
```

You can declare additional Redis options as required by the lab. For example, to build an eviction lab with limited memory:

```yaml
command:
  - redis-server
  - --appendonly
  - "yes"
  - --appendfsync
  - everysec
  - --maxmemory
  - 256mb
  - --maxmemory-policy
  - allkeys-lru
```

This is an **example replacing the `command` section**, not a new service. `maxmemory 256mb` caps the memory Redis uses for memory-policy accounting; `allkeys-lru` lets Redis pick keys to evict when the threshold is reached using an approximated LRU algorithm. Understand that Redis has additional memory overhead outside data counted toward eviction, and the container itself also has its own memory overhead. Do not set an eviction policy on critical business data without evaluating the risk of key loss.

### 8.2. Configuring with a `redis.conf` File

When there are more parameters, you can create a separate Redis configuration file in the lab directory. For example:

```text
redis-lab/
├── compose.yaml
└── redis.conf
```

Sample `redis.conf` for the lab:

```conf
port 6379
appendonly yes
appendfsync everysec
loglevel notice
```

In the Redis service of `compose.yaml`, replace `command` and add the corresponding bind mount:

```yaml
services:
  redis:
    image: redis:7.4-alpine
    ports:
      - "127.0.0.1:6379:6379"
    volumes:
      - redis_dev_data:/data
      - ./redis.conf:/usr/local/etc/redis/redis.conf:ro
    command: ["redis-server", "/usr/local/etc/redis/redis.conf"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  redis_dev_data:
```

`:ro` mounts the file in read-only mode. The configuration file **must exist** at the chosen path before launching. Across operating systems, using a relative path in the same Compose directory helps minimize host path syntax differences.

Distinguish between:

- Redis's `bind`, which determines which address Redis listens on **inside the container**.
- Docker's `ports: "127.0.0.1:6379:6379"`, which determines which address/port Redis is **published on the host**.

If you put `bind 127.0.0.1` inside `redis.conf` when you want to connect to Redis via port mapping, Redis may only listen on the **container's internal** loopback, causing connections from the host or other containers to fail. Determine network boundaries before changing `bind`.

## 9. Safe Connection Principles During Practice

Redis is not an HTTP service with a default login screen. Redis must not be published uncontrolled onto a public network.

For a **personal lab on a single machine**:

- Use `127.0.0.1:6379:6379` instead of exposing all host network interfaces by default.
- Do not store passwords or secret keys in shared example data; keys like `demo:...` should only contain dummy data.
- Only attach containers to the same network when needed, because containers on the same network can reach services according to Docker networking rules.
- Do not treat port binding as an authorization mechanism for multi-user or production environments.

For shared environments or real deployments, enforce proper network controls, authentication (ACL/credentials), and consider TLS when traffic crosses untrusted networks. Credential configuration must follow the system's secret management practices; avoid committing passwords to `compose.yaml` or exposing them on the command line.

A common misconception is that **the official Redis image automatically enables a password simply because you set a `REDIS_PASSWORD` environment variable**. To enforce authentication, you must configure Redis itself (e.g., ACLs or appropriate auth settings) and align the client configuration. Do not arbitrarily disable `protected-mode` to fix a connection error before identifying the network cause.

## 10. Data Lifecycle: RAM, AOF, RDB, and Docker Volumes

Redis keeps active data primarily in RAM. On crashes or restarts, recoverability depends on the enabled persistence mechanism:

| Component | What Does It Do? | What Does It Not Guarantee by Itself? |
| --- | --- | --- |
| **Container/host RAM** | Holds active data while Redis runs | That data remains after an abrupt process termination |
| **RDB snapshot** | Saves a point-in-time data snapshot to a file per conditions/config | Capturing every update made after the snapshot |
| **AOF** | Logs mutations for recovery according to write/sync policy | That every operation returning `OK` is already durable on disk |
| **Docker named volume** | Preserves persistence files across the container lifecycle | That Redis writes data to files if persistence is not enabled/configured properly |
| **Off-host backup** | Enables recovery if the volume or host is corrupted or accidentally deleted | Automatic recovery if restore procedures are never tested |

In the Compose lab in section 6, `appendonly yes` lets Redis write the AOF to the `/data` directory on the volume. After a normal `docker compose down` and `up`, Redis can recover data from the intact file. If the host or volume is deleted, the Docker volume can no longer help recover. For real systems, design separate backups and test restoration.

`docker compose stop`, `docker compose start`, and `docker compose restart` normally manage the existing container's lifecycle. `docker compose down` removes containers/networks while keeping named volumes by default. `docker compose down --volumes` also deletes Compose-managed volumes. **Do not use `--volumes` if you need to keep data.**

## 11. Troubleshooting Common Errors

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| `docker: command not found` | Docker CLI not installed or not in PATH | Verify Docker installation for your OS and open a new terminal |
| `Cannot connect to the Docker daemon` | Docker Engine/Desktop not running or CLI cannot access daemon | Start Engine/Desktop, check `docker info` and socket/daemon permissions |
| `docker compose` not recognized | Missing Compose plugin, Docker version too old | Install/update Compose plugin, run `docker compose version` |
| Image pull fails | Network, registry, proxy, or nonexistent tag | Test `docker pull redis:7.4-alpine`, check connectivity and tag |
| `port is already allocated` / `address already in use` | Host port `6379` already taken | Run `docker ps`, check other Redis services or change host port to `6380` |
| `Connection refused` | Container not running, Redis not ready, or wrong host/port | Check `docker compose ps`, `logs`, `docker compose exec redis redis-cli PING`, port mapping |
| Java in a container cannot connect via `localhost` | `localhost` points to the Java container itself | Use service hostname `redis` on the same Compose network |
| `NOAUTH Authentication required` | Redis has authentication enabled but client sent no credentials | Check Redis config and client credentials; do not disable auth arbitrarily |
| `DENIED Redis is running in protected mode` | Redis rejects access due to protected mode/network settings | Check bind address, topology, and access policy before changing config |
| `MISCONF` or persistence write errors in logs | Redis cannot write RDB/AOF, lacks permissions, or disk full | Inspect `logs`, `INFO persistence`, volume free space, and permissions |
| Deleted container and lost data | Persistence/volume not configured or volume was deleted | Use named volume + AOF/RDB and backup procedure; distinguish `down` from `down --volumes` |
| `docker compose up` succeeds but healthcheck fails | Redis not ready yet or check command fails | Inspect `docker compose ps` and `logs`; run `redis-cli PING` directly inside the service |

### 11.1. If Port 6379 Is Already Used by Another Service

In `compose.yaml`, change:

```yaml
ports:
  - "127.0.0.1:6380:6379"
```

Redis **still listens on 6379 inside the container**, but applications running on the host must use `127.0.0.1:6380`:

```bash
redis-cli -h 127.0.0.1 -p 6380 PING
```

Applications on the same Compose network still use `redis:6379`. Changing the host port does not alter the internal port or Docker DNS routing for the service.

### 11.2. Step-by-Step Diagnostic Order

When an application cannot connect:

1. Confirm Docker Engine is running with `docker info`.
2. Confirm the Redis container is running with `docker compose ps` (or `docker ps` for Method 1).
3. Read `docker compose logs --tail 50 redis` to catch startup, config file, volume, or persistence errors.
4. Try `docker compose exec redis redis-cli PING` to verify **inside** the container.
5. Verify the source address: host apps use the host port; apps on the same Compose network use `redis:6379`.
6. If ACL/TLS is enabled, verify corresponding client settings; only then look for firewall, routing, or network issues.
7. When the problem is latency rather than connection failure, inspect `INFO clients`, `INFO memory`, `SLOWLOG`, and container stats to distinguish network issues from heavy commands.

Following this order avoids changing unrelated settings when the root cause is simply an unready service or wrong hostname.

## 12. Complete Hands-On Lab

**Context:** you need a local Redis instance for a Java application to cache products, user profiles, online user sets, and event streams. You want to be able to tear down/recreate the container while preserving some practice data.

**Step 1.** Create `compose.yaml` as in section 6 and run:

```bash
docker compose config
docker compose up -d
docker compose exec redis redis-cli PING
```

**Step 2.** Write sample data:

```bash
docker compose exec redis redis-cli SET cache:product:9 keyboard EX 300
docker compose exec redis redis-cli HSET user:42 name Linh tier gold
docker compose exec redis redis-cli SADD users:online 42 81
docker compose exec redis redis-cli ZADD leaderboard:weekly 100 user:42 150 user:81
docker compose exec redis redis-cli XADD stream:orders '*' order_id o1001 event created
```

**Step 3.** Inspect data and TTL:

```bash
docker compose exec redis redis-cli GET cache:product:9
docker compose exec redis redis-cli HGET user:42 name
docker compose exec redis redis-cli SCARD users:online
docker compose exec redis redis-cli ZRANGE leaderboard:weekly 0 -1 WITHSCORES
docker compose exec redis redis-cli XRANGE stream:orders - +
docker compose exec redis redis-cli TTL cache:product:9
docker compose exec redis redis-cli INFO persistence
```

**Step 4.** Test recreating the container while preserving the volume:

```bash
docker compose down
docker compose up -d
docker compose exec redis redis-cli HGET user:42 name
docker compose exec redis redis-cli SCARD users:online
```

The `HGET` and `SCARD` commands use keys without TTL in this example, making them suitable for verifying persistence across a restart; the cache key may expire if you wait longer than 300 seconds. Once verified, you can proceed to connect Java on the host using `redis://127.0.0.1:6379`.

**Step 5.** When Redis is no longer needed running, stop it while keeping data:

```bash
docker compose stop
```

Restart with `docker compose start` or `docker compose up -d`. Before ending the lab, clearly distinguish stopping the service, removing containers, and completely resetting data.

## 13. Self-Check Questions

**Question 1.** How does a Redis image differ from a Redis container?

**Answer:** An image is the package used to create containers. A container is an isolated running instance with its own Redis process, configuration, runtime state, and resources.

**Question 2.** Why might `docker exec redis-dev redis-cli PING` return `PONG` while Java on the host still cannot connect?

**Answer:** `docker exec` only checks from inside the container. You need to verify port mapping, the host port, whether Redis is listening on the appropriate interface, and client/firewall settings.

**Question 3.** Why should Compose use `ports: "127.0.0.1:6379:6379"` in a personal-machine lab?

**Answer:** To publish the port only on the host's loopback interface, reducing the chance that the service is accessed directly from other devices on the network. Shared environments additionally require authentication and network protection.

**Question 4.** Why is setting `REDIS_PASSWORD` in `environment` on the Redis service insufficient to enable a password automatically?

**Answer:** The official Redis image does not interpret this variable as an authentication setting by default; Redis must be configured with ACLs or a real authentication mechanism.

**Question 5.** How do `docker compose down` and `docker compose down --volumes` differ?

**Answer:** `down` removes the project's containers and networks while generally keeping named volumes, whereas `down --volumes` also removes Compose-managed volumes and loses Redis data stored inside them.

**Question 6.** Java runs in service `app` in the same Compose project as service `redis`. Should it use `redis://localhost:6379` or `redis://redis:6379`?

**Answer:** Use `redis://redis:6379`. `localhost` inside the Java container points to the Java container itself.

**Question 7.** A volume is attached, but neither AOF nor RDB is appropriately enabled. Can data be guaranteed after deleting and recreating the container?

**Answer:** No. A volume only preserves files; Redis must actually write data to persistence files. You must configure and test recovery according to the chosen mechanism.

**Question 8.** Redis is running, but `INFO memory` shows high RAM growth. What is a sensible next step?

**Answer:** Check key counts/sizes, TTLs, growing data structures, `maxmemory`, and eviction policies, and also check `docker compose stats` to evaluate container resources. Do not treat blindly adding RAM or restarting as a long-term solution.

## 14. Key Takeaways Before the Next Lesson

- **`docker run`** is convenient for quick Redis checks; **Docker Compose** is suited for creating a consistently configured development environment.
- **The right connection address** is the first requirement: the host uses `127.0.0.1` and the published port; containers on the same Compose network use the service name and container port.
- **Port mapping, AOF/RDB, and named volumes** solve different problems: network connectivity, data persistence, and file lifecycle.
- **Do not expose Redis uncontrolled to public networks**. Restrict ports to loopback for local labs and use authentication, ACLs, TLS, and network controls as required in real deployments.
- Once Redis is running, **`PING`, `INFO`, `TYPE`, `TTL`, `SLOWLOG`, and Docker logs** are the starting points for understanding connectivity, data, memory, and performance.
- Standalone mode is the baseline for practicing caching, transactions, and String/Hash/Set/Sorted Set/Stream structures. Replication and Cluster require multiple instances and separate configurations; they do not appear automatically from a single Redis container.

The local Redis environment set up this way can be reused in upcoming exercises on Java clients, key design, caching, TTL, persistence, and performance diagnostics; when moving to shared or production environments, add the corresponding availability, backup, observability, and security requirements.
