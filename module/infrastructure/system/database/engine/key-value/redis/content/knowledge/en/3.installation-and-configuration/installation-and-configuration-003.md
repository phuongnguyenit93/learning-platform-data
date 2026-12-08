# Starting `redis-server` and Checking with `redis-cli`

## 1. Objectives and Practice Model

Redis is a key–value data store commonly used for caching, session data, counters, queues, and Streams. Before working with Strings, Hashes, Sets, Sorted Sets, TTL, persistence, or connecting from Java, you need to know how to start the Redis process, connect to the right address, and verify both read and write capabilities.

After this lesson, you will be able to:

1. Distinguish the server program `redis-server` from the client tool `redis-cli`.
2. Start a Redis instance for learning via a terminal, an OS service, or Docker.
3. Connect with `redis-cli`, use `PING`, `SET`, `GET`, `TTL`, and inspect basic operational information.
4. Identify errors from wrong host/port, port conflicts, authentication, TLS, and network settings.
5. Stop only the Redis process you started without affecting other instances.

In this model, **`redis-server` is the process serving data**; **`redis-cli` is a client** sending commands over a TCP or Unix socket connection. A `PING` command returning `PONG` proves that the client can communicate with the server and that the server is able to process commands at that moment, but does not yet prove that data is persisted or that the configuration is secure enough for production.

~~~mermaid
flowchart LR
    A["Terminal A: redis-server"] --> R[("Redis instance")]
    B["Terminal B: redis-cli"] -->|"PING, SET, GET"| R
    R -->|"PONG, OK, value"| B
    J["Java Application"] -->|"Redis client"| R
~~~

## 2. Preparation and Choosing an Appropriate Port

The examples assume you already have `redis-server` and `redis-cli` in your practice environment, or have Docker and permission to run containers. Check for the binaries:

~~~bash
redis-server --version
redis-cli --version
~~~

These two commands **only display the program versions**; they do not prove Redis is running. If you receive `command not found` or `not recognized`, check the Redis installation and the `PATH` environment variable; you can use Docker to practice without installing both binaries on the host machine.

On Linux and macOS, you can run the binaries directly once installed. On Windows, you can use **WSL** or **Docker**; do not assume a Windows machine has a native `redis-server` supported in the same way as Linux.

Port conventions used in this lesson:

| Startup Method | Redis Address Used by Client | Purpose |
|---|---|---|
| Run directly in terminal | `127.0.0.1:6380` | Practice instance, avoiding port 6379 conflict |
| OS-managed service | Typically `127.0.0.1:6379` under default package configuration | Using an instance already installed on the machine |
| Docker with port mapping in the example below | `127.0.0.1:6381` on host; `6379` inside container | Isolated instance for testing commands |

**`6379` is the commonly used TCP port for Redis, not a mandatory requirement.** Always check the port actually configured and listening. To avoid accidentally operating on a system serving an application, use a dedicated instance and the key prefix `lab:startup:` in the examples.

## 3. Method 1 — Running `redis-server` Directly in a Terminal

### 3.1. Starting in Foreground Mode

In **terminal A** on a machine with Redis installed, run:

~~~bash
redis-server --bind 127.0.0.1 --port 6380 --protected-mode yes
~~~

Meaning of the options:

- `--bind 127.0.0.1`: listens only on the IPv4 loopback address of the machine running Redis, suitable for single-machine practice.
- `--port 6380`: selects a dedicated port for this lesson.
- `--protected-mode yes`: keeps Redis's additional protection mechanism enabled; this is not a substitute for authentication, network segmentation, or TLS in real deployments.

Upon successful startup, the logs typically indicate that Redis is ready to accept connections along with the address/port in use. **Terminal A will continue running the Redis process**, so open **terminal B** to execute test commands. Do not close terminal A while practicing.

If you encounter a port-in-use error (`Address already in use` or similar), inspect the existing instance or choose another port and update `-p` in all subsequent `redis-cli` commands. Do not arbitrarily kill a running process just to free up a port.

### 3.2. Starting from a Configuration File

Redis also supports reading settings from a file:

~~~bash
redis-server /path/to/redis.conf
~~~

Example of key configuration lines in a file for local practice:

~~~conf
bind 127.0.0.1
port 6380
protected-mode yes
daemonize no
~~~

These lines correspond to the options in section 3.1; `daemonize no` keeps the process in the foreground to observe logs and stop it from the terminal. The example file must exist at the path passed to the command, and paths, write permissions, and persistence settings must match the environment.

Not every instance uses the same configuration set by default: servers managed by systemd, containers, and manually launched processes may load different files. Read the startup logs to see which configuration is actually in use.

### 3.3. Stopping a Server Running in the Foreground

For the instance just started in terminal A, you can press **Ctrl+C** to request the process to stop via Redis's signal handler. Observe the logs before considering the shutdown complete. Whether RDB/AOF writes and other shutdown tasks occur depends on the persistence configuration.

Do not confuse closing the `redis-cli` window with stopping the server: `QUIT` or Ctrl+C in terminal B only ends the client session; Redis in terminal A keeps running.

## 4. Method 2 — Checking an OS-Managed Redis Service

On Linux systems using systemd, if Redis is installed as a service, the unit name may be `redis-server` (common in some Debian/Ubuntu packages) or `redis` depending on the distribution.

~~~bash
sudo systemctl start redis-server
sudo systemctl status redis-server --no-pager
~~~

When status shows `active (running)`, it indicates the service is running; you should still use `redis-cli` to verify the port and actual responsiveness. If it reports `Unit redis-server.service not found`, check the service name and how Redis is installed in that environment instead of repeating the same command.

For an instance using port 6379 on loopback:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 PING
~~~

If you administer a test instance and need to stop the exact service you started, you can run `sudo systemctl stop redis-server`. Do not run this command on a service serving another system.

**Distinguish three process management methods:** a foreground terminal process is stopped in the terminal running it; Redis run by systemd is managed by systemd; Redis in Docker is managed with Docker commands. Do not assume one stop command applies to every case.

## 5. Method 3 — Starting Redis with Docker

If Docker is available, create a separate test Redis container. The example uses tag `redis:7` for illustration; for long-term deployments, choose and pin a tested image version.

~~~bash
docker run --rm -d --name redis-lab -p 127.0.0.1:6381:6379 redis:7
~~~

In this command:

- `--name redis-lab` names the container for easy inspection.
- `-d` runs the container in the background; `--rm` automatically removes the container when stopped.
- `-p 127.0.0.1:6381:6379` maps **port 6381 on the host's loopback** to **port 6379 inside the container**; it does not publish the host port to all network addresses.
- `redis:7` is the example image/tag. The command may pull the image from the registry if the machine does not have it yet.

Check the container and view logs:

~~~bash
docker ps --filter name=redis-lab
docker logs --tail 30 redis-lab
~~~

The check least dependent on host configuration is running `redis-cli` **inside the container**:

~~~bash
docker exec redis-lab redis-cli PING
~~~

Expected output: `PONG`. If the host has `redis-cli` and the container allows connections through the mapped port, you can test from the host:

~~~bash
redis-cli -h 127.0.0.1 -p 6381 PING
~~~

If calling from the host fails while `docker exec` returns `PONG`, check the port mapping, bind/protected-mode configuration or ACLs of Redis inside the container, as well as the firewall and how Docker networking works on your operating system. Do not automatically disable `protected-mode` or open the port to public networks as a fix.

Stop **only the test container** when done:

~~~bash
docker stop redis-lab
~~~

This example attaches no data volume, and `--rm` removes the container upon stopping. Therefore, **do not use this example container to hold data you need to keep**. Persisting data for Docker Redis requires proper RDB/AOF configuration and volumes; that topic belongs to the Redis persistence section.

## 6. Quick Check with `redis-cli`

### 6.1. Connecting and `PING`

Assuming you chose **Method 1** on port 6380, in **terminal B**:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 PING
~~~

Expected output:

~~~text
PONG
~~~

Parameters:

- `-h 127.0.0.1` specifies the Redis host address.
- `-p 6380` specifies the Redis TCP port.
- `PING` is the command sent to Redis. It can be written in lowercase, such as `ping`.

**If using systemd or Docker, replace the port with the actual port** chosen in section 4 or 5. When `redis-cli` is run without `-h` or `-p`, it typically tries loopback and port 6379; this can easily make you inspect a different instance by mistake.

### 6.2. Verifying Write, Read, and TTL

Receiving only `PONG` is not enough to verify the data read/write path. Test with a dedicated key with a short time-to-live:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 SET lab:startup:message hello EX 60
redis-cli -h 127.0.0.1 -p 6380 GET lab:startup:message
redis-cli -h 127.0.0.1 -p 6380 TTL lab:startup:message
redis-cli -h 127.0.0.1 -p 6380 DEL lab:startup:message
redis-cli -h 127.0.0.1 -p 6380 EXISTS lab:startup:message
~~~

| Command | Meaning | Typical Output |
|---|---|---|
| `SET ... hello EX 60` | Write String with 60-second lifetime | `OK` |
| `GET ...` | Read back the written value | `"hello"` or `hello` depending on display mode |
| `TTL ...` | Read remaining seconds | Non-negative integer if key has not expired |
| `DEL ...` | Delete the key | `(integer) 1` when the key still exists |
| `EXISTS ...` | Check key after deletion | `(integer) 0` |

Timing between commands matters: if the key expires before `GET` or `DEL`, the results will differ from the example. `TTL` can return `-1` if the key exists without an expiration, or `-2` when the key does not exist. Do not treat `TTL` decreasing every second as a Redis bug.

From this check, you can confirm the client connects to the server, Redis accepts writing and reading a String, and the basic TTL mechanism works. It still does not replace access-control checks, performance monitoring, or data recovery testing.

### 6.3. Using Interactive Mode

You do not need to open a new connection for each command. Launch `redis-cli` without a Redis command to enter interactive mode:

~~~bash
redis-cli -h 127.0.0.1 -p 6380
~~~

Example of an interactive session:

~~~text
127.0.0.1:6380> PING
PONG
127.0.0.1:6380> SET lab:startup:counter 10 EX 60
OK
127.0.0.1:6380> INCR lab:startup:counter
(integer) 11
127.0.0.1:6380> GET lab:startup:counter
"11"
127.0.0.1:6380> DEL lab:startup:counter
(integer) 1
127.0.0.1:6380> QUIT
~~~

`INCR` shows that Redis recognizes integers represented as Strings and can increment the value atomically on a key. The displayed prompt may vary by version and environment; the main thing to verify is the server's response. The `QUIT` command only closes the interactive session.

### 6.4. Distinguishing Access Permissions from Business Outcomes

Not every valid command is permitted on every Redis instance. For instance, an application user might be granted `GET` and `SET` permissions but denied `CONFIG` or `INFO`. A `NOPERM` response means you need to check the applied ACL, not necessarily that Redis is broken.

In a Java application, corresponding operations can be sent using Lettuce, Jedis, or another Redis client. **Host, port, TLS, user, database, and timeout in the Java configuration must point to the exact same instance** verified with `redis-cli`; if the two clients use different hosts/ports, CLI test results do not confirm the application is hitting the same Redis.

## 7. Checking Server Information After Connecting

### 7.1. Reading Basic Metric Sections

With appropriate permissions, run:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 INFO server
redis-cli -h 127.0.0.1 -p 6380 INFO clients
redis-cli -h 127.0.0.1 -p 6380 INFO memory
redis-cli -h 127.0.0.1 -p 6380 INFO persistence
redis-cli -h 127.0.0.1 -p 6380 INFO replication
~~~

| Section | Suggested Fields to Observe | Meaning |
|---|---|---|
| `INFO server` | `redis_version`, `redis_mode`, `tcp_port`, `uptime_in_seconds` | Shows version, operating mode, port, and uptime |
| `INFO clients` | `connected_clients`, `blocked_clients` | Number of connected clients and clients waiting on blocking commands |
| `INFO memory` | `used_memory_human`, `used_memory_peak_human` | Current memory usage and recorded peak |
| `INFO persistence` | RDB/AOF status | Indicates status of persistence mechanisms if enabled |
| `INFO replication` | `role` and replica info | Identifies primary/replica role and replication status |

To verify the server handles standard operational queries, you can also run:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 DBSIZE
redis-cli -h 127.0.0.1 -p 6380 ROLE
~~~

`DBSIZE` returns the number of keys in the currently selected logical database, not the total keys across all databases, and it does not indicate Redis health. `ROLE` reports the current replication role of Redis; detailed interpretation depends on the operating mode.

### 7.2. Verifying the Right Instance and Database

If `PING` succeeds but the application cannot see keys, check:

1. Whether `redis-cli` and the application use the same **host, port, TLS, and ACL user**.
2. Whether both connect to the same Redis instance, or the same cluster/node per the deployed architecture.
3. In standalone Redis, whether both select the same **logical database**; the default is usually database `0`.
4. Whether keys have a different prefix, were deleted, were evicted, or expired due to TTL.

In standalone Redis, you can select a database with the `-n` option:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 -n 0 PING
~~~

**Redis Cluster only supports database 0 and does not support `SELECT` to switch logical databases.** Therefore, do not use `-n 1` as a check on Redis Cluster. When using a cluster, configure the Redis client to support redirection tracking and the appropriate addressing model.

### 7.3. Quickly Measuring Client-Observed Latency

If you have confirmed the server is up but operations remain slow, you can use round-trip latency monitoring mode:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 --latency
~~~

The command runs continuously until you press **Ctrl+C**; measurements include network round-trip and queueing, **not only execution time of a single command** on the server. For deeper analysis, combine application p95/p99 metrics, `SLOWLOG`, and system state. Do not confuse a single `PING` check with performance or sustained availability testing.

## 8. Connecting When Redis Uses Authentication or TLS

Passwordless commands in earlier sections are only for learning environments or instances configured to allow them. Real systems may enable ACLs, authentication, and TLS.

With ACL-enabled Redis, you can enter the password via the `redis-cli` prompt:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 --user app-user --askpass PING
~~~

The CLI will prompt for the password. Only use an account with the necessary permissions; `app-user` here is an example and must be replaced with the actual ACL user. Prefer interactive password prompts rather than putting the password directly after `-a` or embedding it in a URI/shell history.

If the endpoint uses TLS with a trusted CA:

~~~bash
redis-cli --tls -h redis.example.internal -p 6380 --cacert /path/to/ca.pem --user app-user --askpass PING
~~~

The host, port, and CA file here **are illustrative values** and must be replaced according to your actual infrastructure. Some systems also require a client certificate and private key; in that case configure `--cert` and `--key` accordingly. A non-TLS TCP connection to a TLS-only port may be closed or time out.

For network-deployed Redis, control bind/firewall, ACLs, TLS, and internal networking according to your architecture. Do not disable `protected-mode` or expose `0.0.0.0:6379` to the Internet just to bypass a connection error.

## 9. Common Errors and How to Identify Causes

| Symptom | Possible Cause | Next Check |
|---|---|---|
| `redis-server: command not found` or `redis-cli: command not found` | Binary missing or `PATH` incorrect | Verify installation, use the exact binary path, or use Docker |
| Redis log reports `Address already in use` | Another process is already listening on the port | Check ports, PID, configuration; pick an unused port for the lab |
| `Could not connect ... Connection refused` | No process listening on host:port, or inappropriate bind | Check server logs, verify port, Docker mapping, and target address |
| Connection hangs or times out | Network path issue, firewall, TLS/TCP port mismatch, or overloaded server | Verify network route, listening service, TLS mode, and server metrics |
| `NOAUTH Authentication required` | Server requires authentication | Use the proper ACL user/password per configuration |
| `WRONGPASS` or `NOPERM` | Invalid credentials or insufficient command permissions | Check user, ACL permissions, and access policy |
| `DENIED Redis is running in protected mode` | Protection config rejects external connections | Check bind/network and deploy secure authentication |
| `PING` succeeds but `GET` returns nil | Wrong instance/database/key or key TTL expired | Cross-check host/port, database, key prefix, and TTL |
| Docker container runs but host cannot connect | Port mapping, networking mechanism, or Redis config inside container | Try `docker exec ... redis-cli PING`, check `docker ps` and logs |

On Linux, you can see which ports are listening using:

~~~bash
ss -ltn
~~~

On Windows PowerShell, you can check a host port with:

~~~powershell
Get-NetTCPConnection -LocalPort 6380 -ErrorAction SilentlyContinue
~~~

These two commands help inspect sockets, but you still need to cross-check the process, permissions, and Docker status. Do not assume that because a port is open it is definitely the expected Redis instance.

### Step-by-Step Diagnostic Flow

~~~mermaid
flowchart TD
    A["Run redis-cli PING"] --> B{"Got PONG?"}
    B -- "Yes" --> C["Try SET / GET / TTL with lab key"]
    C --> D{"Read/write works?"}
    D -- "Yes" --> E["Inspect INFO and verify app uses same endpoint"]
    D -- "No" --> F["Check ACL, database, TTL, and key prefix"]
    B -- "No" --> G{"TCP connects?"}
    G -- "No" --> H["Check process, bind, host:port, Docker, and firewall"]
    G -- "Yes" --> I["Check authentication, TLS, and error response"]
~~~

## 10. Reinforcement Exercises

**Exercise 1 — Confirm two independent terminals.** Start Redis on `127.0.0.1:6380` in terminal A; from terminal B execute `PING`, `SET`, and `GET`. While Redis keeps running, close the `redis-cli` session, reopen it, and verify the server still responds.

**Exercise 2 — Observe TTL.** Write `SET lab:startup:ttl demo EX 15`, read `TTL` several times within 15 seconds, and run `GET` after expiration. Explain `-2` versus `-1` returned by `TTL`.

**Exercise 3 — Distinguish ports.** If using Redis on 6380, try `redis-cli -h 127.0.0.1 -p 6382 PING` when no Redis runs on 6382. Compare the connection failure message with the `PONG` response on the right port. Do not use a port belonging to another application for testing.

**Exercise 4 — Observe lifecycle.** Check `INFO server` to read `tcp_port` and `uptime_in_seconds`. Stop only your test instance using the method with which it was started, then run `PING` again and explain why it no longer responds.

## 11. Lesson Completion Checklist

- [ ] Know where Redis is running: foreground process, systemd, or container.
- [ ] Know the exact host/port and can run `redis-cli ... PING` and receive `PONG`.
- [ ] Can write, read, check TTL, and delete a key with a test prefix.
- [ ] Can inspect version, port, clients, and role when authorized.
- [ ] Can distinguish connection errors, ACL/TLS errors, and queries against the wrong database/key.
- [ ] Can stop the right test Redis instance according to how it was started and understand the environment's persistence limits.

**Remember:** `redis-server` provides the Redis service; `redis-cli` is just one of the clients used to inspect and send commands. To conclude an instance is working properly, verify the connection address, `PING` response, read/write operations, data lifetime, and actual deployment configuration.
