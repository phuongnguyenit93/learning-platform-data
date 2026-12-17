# Sharing Upstream State Across Workers with `zone` in Nginx

## 1. The problem: multiple workers load-balancing one backend group

In the **NETWORK_PROXY_NGINX** module, learners configure Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load-balancing algorithms, TLS/HTTPS, caching, WebSockets, gRPC, access control, rate limiting, logging, and backend troubleshooting. When Nginx runs **multiple worker processes**, the critical question is not only “which server gets the request?” but also **do all workers share the same view of the backend group's state?**

Suppose Nginx runs four workers and two backends:

~~~text
                   Nginx master
                        |
           +------------+------------+------------+
           |            |            |            |
        worker 1     worker 2     worker 3     worker 4
           |            |            |            |
           +------------+------------+------------+
                                |
                          upstream app_pool
                           /          \
                app-1:3001             app-2:3002
~~~

Each worker independently handles assigned connections and requests. If every worker tracks connection counters, backend attempts, or failure states solely in its own private memory, one worker might view app-1 as overloaded or failing while another worker lacks that information.

The **zone** directive inside an **upstream** block declares a **shared memory zone**. This region stores the upstream group's runtime configuration and state so workers in the **same Nginx instance** can share it.

Opening example:

~~~nginx
http {
    upstream app_pool {
        zone app_pool 64k;
        least_conn;

        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
~~~

**zone app_pool 64k;** creates a memory region named **app_pool** sized at **64 KiB** for shared upstream data. The **64k** value is merely illustrative; the region must be large enough for your server list and enabled features.

**Core takeaway:** `zone` **shares upstream state across workers**, which does not mean all data, memory, connections, or user sessions in Nginx are shared.

### Learning objectives

After this lesson, you will be able to:

1. Explain why multiple workers benefit from consistent upstream state in certain algorithms.
2. Use the correct syntax **zone <name> <size>;** inside an **upstream** block.
3. Distinguish **upstream config**, **runtime state**, **keepalive connections**, **application sessions**, and **caching**.
4. Describe how `zone` affects **least_conn**, **max_conns**, passive failure tracking, **max_fails**, and **fail_timeout**.
5. Understand sharing boundaries: workers of one Nginx instance only, not across separate hosts or containers.
6. Observe real backends via logs, test concurrent connections, and analyze skewed distributions.
7. Handle reloads, config edits, dynamic DNS, Nginx versions, and failover plans carefully.

## 2. Upstreams and workers: identical config does not guarantee identical state

### 2.1. Nginx master and workers

In the standard Nginx architecture:

- The **master process** reads configuration, manages worker lifecycles, and coordinates config reloads.
- **Worker processes** run event loops handling connections, requests, and upstream communication.
- A client does not “own” a fixed worker across all requests. Multiple connections or reconnects can land on different workers.
- Worker count is controlled by **worker_processes** in the main context; **auto** derives it from CPU info visible to Nginx.

Example:

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    upstream app_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location / {
            proxy_pass http://app_pool;
        }
    }
}
~~~

Worker 1 and worker 2 both know **app_pool** contains two servers because both loaded the same config. However, **knowing the same server list** does not mean **sharing the same live counters that change over time**.

### 2.2. Static configuration vs. runtime state

| Information type | Example | Why distinguish them? |
| --- | --- | --- |
| Group configuration | Two backends **127.0.0.1:3001** and **:3002** | Declared in config files; does not change per request. |
| Algorithm | **least_conn**, round robin, or **ip_hash** | Governs peer selection rules. |
| Configured weight | **weight=2** | Input to the distribution algorithm. |
| Active connections | App-1 has 30 active requests/connections, app-2 has 5 | Changes continuously; critical for **least_conn** and **max_conns**. |
| Passive failure/availability state | Unsuccessful connection count; peer temporarily unavailable | Can influence which server is chosen next. |
| User sessions | Login data in application RAM | **Not** upstream state managed by `zone`. |
| HTTP cache | Cached responses in Nginx cache zones/files | Separate cache mechanism, not the upstream `zone`. |

**zone** enables workers to share the **upstream group's configuration and runtime state** as supported by the module/version. It does not create an application database or synchronize arbitrary objects in worker memory.

### 2.3. Without zone: what can happen?

Consider **least_conn**: it prefers the backend with fewer active connections, factoring in weights. Without a shared zone, connection counts and peer status can remain isolated per worker. Consequently, each worker decides using **its own local view**, unaware of connections held by other workers.

Suppose two workers see:

~~~text
Worker A sees:
  app-1: 5 connections managed by A
  app-2: 2 connections managed by A

Worker B sees:
  app-1: 0 connections managed by B
  app-2: 6 connections managed by B
~~~

Using local views, worker A picks app-2 while worker B picks app-1. This is **not necessarily wrong** or fatal; default balancing still runs. Yet when decisions should reflect **total active connections across the Nginx instance**, shared state gives workers a consistent picture.

## 3. Syntax and placement of zone

### 3.1. Standard syntax

~~~nginx
http {
    upstream <group_name> {
        zone <zone_name> <size>;

        server <backend_address_1>;
        server <backend_address_2>;
    }
}
~~~

Practical example:

~~~nginx
http {
    upstream catalog_nodes {
        zone catalog_state 128k;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name catalog.example.test;

        location /catalog/ {
            proxy_set_header Host $host;
            proxy_pass http://catalog_nodes;
        }
    }
}
~~~

Components:

| Component | Role |
| --- | --- |
| **upstream catalog_nodes** | Logical name of the backend server group. |
| **zone** | Directive registering a shared memory zone for the upstream group. |
| **catalog_state** | Name of the shared memory region; not a hostname or file path. |
| **128k** | Memory size in Nginx-supported size units. |
| **server 10.20.1.11:8080** | A specific backend member. |
| **proxy_pass http://catalog_nodes;** | Instructs the HTTP proxy to use this upstream group. |

In the example, **catalog_nodes** and **catalog_state** have different names for clarity; naming them identically is also very common:

~~~nginx
upstream catalog_nodes {
    zone catalog_nodes 128k;
    server 127.0.0.1:3001;
    server 127.0.0.1:3002;
}
~~~

### 3.2. Valid context

**zone is an upstream directive** in the HTTP upstream module. You cannot move it arbitrarily into `server` or `location`:

~~~nginx
http {
    upstream app_pool {
        zone app_pool 64k;  # VALID
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;

        location / {
            # INVALID: do not declare zone inside location.
            # zone app_pool 64k;
            proxy_pass http://app_pool;
        }
    }
}
~~~

The **upstream** block belongs to the **http** context. When using **include** files, the effective context depends on **where the include is placed**, not the directory name on disk.

### 3.3. Notes on naming and sizing

- A shared memory zone name is an **internal resource identifier within one Nginx instance**, not a cross-machine sync mechanism.
- Use clear names like **catalog_state** or **payments_upstream_state** to avoid confusion when reading configs and logs.
- The size must fit the group's data structures. **64k/128k** are illustrative examples, **not mandatory sizes for every project**.
- Certain configs allow multiple upstream groups to share a zone name under module rules, though you should avoid doing so without a clear purpose and verifying sizing and compatibility.
- This memory region does not buffer request/response bodies; enlarging `zone` will not speed up file transfers or increase backend connection capacity.

## 4. What is the scope of a shared memory zone?

A conceptual view:

~~~mermaid
flowchart TB
    MASTER["Nginx master"]
    Z["Shared memory zone<br/>catalog_state"]
    W1["Worker 1"]
    W2["Worker 2"]
    W3["Worker 3"]
    A["Backend A"]
    B["Backend B"]
    MASTER --> W1
    MASTER --> W2
    MASTER --> W3
    W1 <-->|"Read/update state"| Z
    W2 <-->|"Read/update state"| Z
    W3 <-->|"Read/update state"| Z
    W1 --> A
    W2 --> B
    W3 --> A
~~~

In this model:

- The **shared zone** is memory accessible to workers of the **same Nginx instance**.
- When algorithms or upstream logic update shared state, other workers use that data for subsequent decisions.
- Nginx handles synchronization internally when updating shared structures; administrators do not write locks or manage raw memory.
- Zone memory is bounded in size. It does not store all requests, TCP sockets, or full application payloads.

### 4.1. Sharing scope never crosses instance boundaries

Suppose a system runs two Nginx pods:

~~~text
                  External load balancer
                      /              \
               Nginx pod A         Nginx pod B
               zone app_state      zone app_state
                /      \            /      \
              app1    app2         app1    app2
~~~

Even though both pods declare **zone app_state 128k;**, those are **two completely separate memory regions** inside two distinct Nginx processes in separate runtimes. Pod A does not synchronize connection counts, error states, or effective weights with pod B via `zone`.

The same holds for two VMs or two separate Nginx master instances on the same host. Cluster-wide coordination requires an external architecture, not just matching zone names.

### 4.2. Zone is not a copyable file

You will not find a file like **/var/cache/nginx/app_state** holding upstream data just because you declared **zone app_state 128k;**. It is **shared memory** managed by Nginx. You cannot copy that memory to another host like a JSON file to restore state.

### 4.3. Zone does not manage application sessions

Suppose a user logs in and backend A stores:

~~~text
session_id=abc123
user_id=42
expires=...
~~~

inside backend A's RAM. If Nginx routes the next request to backend B, **the upstream zone does not carry that session to B**. You need a shared session store, stateless tokens, or another mechanism to preserve login behavior.

## 5. least_conn: benefits of shared connection counts

**least_conn** picks the backend with fewer active connections per algorithm rules, factoring in weights. With multiple workers, a shared zone lets workers consult the group's shared connection state instead of only their own worker-local counts.

Example:

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;
        least_conn;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
        server 10.20.1.13:8080;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
~~~

Suppose at one instant, Nginx holds these active connections:

| Backend | Worker 1 | Worker 2 | Worker 3 | Total |
| --- | ---: | ---: | ---: | ---: |
| app-1 | 6 | 7 | 5 | **18** |
| app-2 | 4 | 1 | 3 | **8** |
| app-3 | 2 | 2 | 2 | **6** |

If backends have equal weight and are healthy, a **least-connections** decision favors the peer with fewer active connections, such as app-3. This table shows a static snapshot; in live systems, numbers change concurrently and the algorithm also handles ties, peer caps, and other conditions.

Do not infer that **every selection always hits the backend with the fewest queued business tasks**: Nginx mainly sees **proxy-layer connections**, not CPU usage, DB query counts, or per-request business complexity.

### 5.1. Short requests vs. long requests

Two backends handling identical request counts per minute can hold vastly different active connections:

~~~text
Backend A:
  100 ultra-short requests, fast responses
Backend B:
  100 streaming requests or long-lived connections
~~~

**least_conn** helps when connection hold times differ unevenly. A shared zone makes active connection state instance-wide within **one Nginx instance**. However, for HTTP/2 and gRPC, distinguish connections from streams/RPCs: **a single HTTP/2 connection can carry many RPCs**. The algorithm does not schedule by CPU or individual RPC cost.

### 5.2. Is zone mandatory whenever using least_conn?

Not every **least_conn** configuration strictly requires `zone` to run. Yet when multiple workers need more consistent connection tracking, declaring `zone` is a helpful choice. Base the final decision on Nginx version, operational requirements, and load testing.

## 6. max_conns: the big difference between per-worker and group-wide limits

**max_conns** on an upstream **server** line caps **active** connections to that backend. Here the effect of a shared zone stands out clearly.

### 6.1. Without zone

~~~nginx
http {
    upstream app_pool {
        server 127.0.0.1:3001 max_conns=20;
        server 127.0.0.1:3002 max_conns=20;
    }
}
~~~

Without a shared memory zone for the upstream, **max_conns** active connection limits apply **independently per worker**. With four workers, setting **max_conns=20** does not mean Nginx allows at most 20 total active connections to backend 3001. Each worker gets its own limit.

Simple illustration counting active connections managed per worker:

| Worker | Active count toward backend 3001 per config |
| --- | ---: |
| Worker 1 | Up to 20 |
| Worker 2 | Up to 20 |
| Worker 3 | Up to 20 |
| Worker 4 | Up to 20 |
| **Theoretical sum across four workers** | **Up to ~80 active connections** |

This number illustrates **per-worker limits**, not a precise prediction of TCP sockets at all times. Request distribution, retries, keepalive, and runtime conditions also affect socket counts.

### 6.2. With zone

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;

        server 127.0.0.1:3001 max_conns=20;
        server 127.0.0.1:3002 max_conns=20;
    }
}
~~~

When upstream state lives in a shared zone, the server's **active connections** limit applies across **all workers in the same Nginx instance** rather than multiplying per worker.

| Condition | How to interpret `max_conns=20` |
| --- | --- |
| Without zone | Active connection cap to backend usually applies **per worker**. |
| With zone | Active connection cap is coordinated **across workers in the instance**. |
| With upstream keepalive | Actual TCP socket count can **exceed `max_conns`** due to idle keepalive sockets. |
| With multiple Nginx instances | Each instance keeps its own zone and cap; no cluster-wide cap. |

**Crucial point:** **`max_conns` is not a hard cap on all TCP sockets**. Under HTTP upstream module behavior, idle keepalive connections across workers or multiple Nginx instances can still push total backend connections past **`max_conns`**. Protecting a backend requires combining backend-side limits, resources, and capacity planning.

### 6.3. Example protecting a resource-constrained backend

~~~nginx
http {
    upstream report_service {
        zone report_service 128k;
        least_conn;

        server 10.20.1.11:8080 max_conns=50;
        server 10.20.1.12:8080 max_conns=50;
    }

    server {
        listen 8080;

        location /reports/ {
            proxy_connect_timeout 3s;
            proxy_read_timeout 60s;
            proxy_pass http://report_service;
        }
    }
}
~~~

The intent is preventing each worker from believing it can open up to 50 active connections independently. Still, when both backends reach their cap or become unavailable, excess requests can fail or need an appropriate queuing mechanism; `zone` does not create an unbounded queue.

**Rate limiting** requests/second with **limit_req** is a separate concern. Upstream **max_conns** does not replace client request rate limits or application quotas.

## 7. Passive failure state: max_fails and fail_timeout

Nginx tracks unsuccessful upstream communication attempts and temporarily marks a backend unavailable per module rules.

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;

        server 10.20.1.11:8080 max_fails=2 fail_timeout=10s;
        server 10.20.1.12:8080 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_next_upstream error timeout;
            proxy_pass http://app_pool;
        }
    }
}
~~~

In this example:

- **max_fails=2**: number of failed attempts counted within **fail_timeout** before the peer may be considered unavailable.
- **fail_timeout=10s**: both the failure counting window and the temporary exclusion duration once the threshold is reached.
- **proxy_next_upstream error timeout**: lists conditions allowing Nginx to try another upstream; which errors count as “unsuccessful attempts” depends on module rules.
- **zone**: allows group runtime state, including passive-failure tracking state, to be shared across workers as supported by the upstream module.

### 7.1. Without zone: failure views can diverge

Suppose app-1 drops connections when worker A tries it. Worker A logs the failure. If peer state and failure counters are unshared, worker B remains unaware and keeps trying app-1.

With a shared zone, workers coordinate via shared group state. That makes temporary peer exclusion and retries more consistent. **Yet zone still does not detect failures before real requests fail.**

### 7.2. Passive failures are not active health checks

~~~text
Passive:
  Real request arrives -> Nginx tries backend -> failure occurs -> recorded
  -> peer may be temporarily avoided if threshold met

Active:
  An active health checker periodically sends probes to /health
  -> evaluates response -> updates backend status
~~~

**zone does not automatically enable active health checks**. Certain Nginx products/versions provide active health checks or dynamic upstream APIs under supported features; standard Nginx Open Source does not include all of those automatically.

### 7.3. Do HTTP 404 and 500 mark a backend failed?

Not every HTTP status from a backend marks a peer unhealthy:

- Connection errors, timeouts, and specific transport errors normally count as unsuccessful attempts per **proxy_next_upstream** rules.
- Statuses like HTTP 500 may count depending on **proxy_next_upstream** configuration.
- Application responses like **404** are not proof a backend is dead and normally do not mark a peer down this way.

Thus, if a backend returns HTTP 200 with broken JSON, or 404 due to a missing route, **zone will not detect “business errors.”** Separate application monitoring/health evaluation is essential.

### 7.4. Single-server group limitation

**max_fails** and **fail_timeout** behave specially when an upstream group contains only one server: Nginx cannot simply take the sole server offline and switch elsewhere. Never use a single-backend lab to draw conclusions about multi-backend peer exclusion.

## 8. zone is not a shared keepalive pool

Nginx can retain idle upstream connections for reuse to save TCP handshake overhead. However, the **upstream keepalive cache** is managed per worker; adding `zone` does not turn it into an instance-wide connection pool.

Example:

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;

        keepalive 32;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_pass http://app_pool;
        }
    }
}
~~~

Here, **keepalive 32** configures the number of **idle upstream connections cached per worker** per module rules; it **does not mean all four workers share only 32 idle TCP sockets total**.

| Resource | Shared by upstream zone? |
| --- | --- |
| Upstream group runtime config and state as supported by module | **Yes** |
| Active connection info used for peer selection/limits | **Yes**, via shared zone |
| Passive peer failure state | **Can be shared**, depending on module/version |
| Per-worker idle upstream keepalive cache | **No** |
| Client TCP connections bound to a worker | **No** |
| Active upgraded WebSocket connections | **No** |
| Application sessions in backend RAM | **No** |
| **proxy_cache** HTTP response cache | **Not part of this upstream zone** |

Nginx uses **other modules' shared memory zones**—such as cache metadata zones or request rate-limit zones—which should not be confused with upstream zones.

## 9. How does zone relate to round robin, ip_hash, and hash consistent?

### 9.1. Round robin

Round robin is the default HTTP upstream selection mechanism. Nginx distributes requests with or without `zone`. `zone` does not convert round robin into a “CPU-aware” or “least-request” algorithm.

~~~nginx
upstream web_nodes {
    zone web_nodes 128k;

    server 10.20.1.11:8080 weight=2;
    server 10.20.1.12:8080 weight=1;
}
~~~

**weight** shapes selection probability in the algorithm; it guarantees neither exact short-window ratios nor healthy backends.

### 9.2. ip_hash

~~~nginx
upstream sticky_nodes {
    zone sticky_nodes 128k;
    ip_hash;

    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
}
~~~

**ip_hash** picks backends from client IP keys: typically the first three octets for IPv4, full address for IPv6. `zone` helps coordinate peer state across workers, yet **does not turn ip_hash into a shared session store**, cannot guarantee clients keep the same IP, and cannot preserve sessions if a backend dies.

Especially behind a load balancer, **$remote_addr** may be the LB's IP. For `ip_hash` to see effective client IPs, configure **RealIP/trusted proxies** properly. Sharing upstream state **cannot validate X-Forwarded-For**.

### 9.3. hash ... consistent

~~~nginx
upstream key_nodes {
    zone key_nodes 128k;
    hash $request_uri consistent;

    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
}
~~~

This merely illustrates URI hashing, **not user session affinity**. Consistent hashing reduces how many keys move when adding/removing nodes compared to some simple hashes, yet **remapping still occurs** and `zone` does not migrate application data.

If genuine session persistence is needed, decouple routing from session storage using a shared store or verified tokens.

## 10. Dynamic DNS and runtime upstream updates

Some systems avoid static backend IPs and rely on **DNS/service discovery**. For instance, **api.internal.example** can change IPs as pods scale or restart.

Distinguish two mechanisms:

| Mechanism | Typical behavior | Role of `zone` |
| --- | --- | --- |
| Static backend hostname in config | Hostname is typically resolved when Nginx loads config | `zone` can share upstream state, yet **does not automatically refresh DNS**. |
| Runtime upstream member updates via supported mechanism | Nginx must store/update backend config in runtime state | Certain dynamic update features require or use a shared zone. |
| **proxy_pass** with variables and **resolver** | Nginx resolves hostnames at runtime via resolver rules | Separate target-resolution mechanism with its own semantics; **zone** alone is not enough. |

Certain Nginx versions/editions support **resolve** on upstream servers alongside **resolver** and a shared zone for dynamic address updates. Support varies by version and distribution, so verify docs **for your exact running version** before using it.

What never changes:

- **zone is not a DNS resolver**;
- **zone is not automatic backend discovery**;
- declaring a memory zone alone never enables hot reloads or membership updates.

If 502 errors appear after a backend changes IP, inspect hostname resolution, when Nginx resolves/updates addresses, backend health, and logs—never raise `zone` size expecting it to fix DNS.

## 11. Configuration changes, reloads, and shared state lifecycle

Standard workflow when editing upstreams:

~~~bash
# Validate syntax and config loading conditions.
sudo nginx -t

# Inspect effective configuration after includes.
sudo nginx -T

# Reload only if validation succeeds.
sudo nginx -s reload
~~~

A valid reload starts a new generation of workers handling the new config while older workers drain existing connections via graceful reload. Briefly, old and new worker generations coexist.

### 11.1. What happens to zone during a reload?

Shared memory zones with matching names and compatible configurations **can be reused or managed across reloads per Nginx mechanics**. Still, never treat **zone** as durable storage guaranteed to retain counters across every config change, binary upgrade, or restart.

- **Full restart:** runtime counters in the old instance's memory do not persist to the new instance.
- **Reload:** Nginx manages shared zones across config generations, yet changes in name, size, structure, or upstream entries can affect state retention.
- **Membership/weight changes:** even when memory persists, backend selections and load balances can shift.
- **Multiple instances/pods:** restarting pod A never transfers A's zone to pod B.

If business logic requires zero lost sessions, accurate transaction counters, or multi-day backend health history, persist them in proper external systems rather than relying on `zone`.

### 11.2. Careful rollout

Safe change workflow:

1. Confirm Nginx version, backend server list, and config context.
2. Run **nginx -t** to verify syntax, zone name, and size.
3. Reload only with a rollback plan ready in case backends or routes misbehave.
4. Inspect response statuses, **$upstream_addr**, backend connections, and upstream errors after reload.
5. For long-lived connections (WebSockets/streaming), check worker transition and timeout closure behavior.
6. Never conclude from a few successful requests that state stayed identical across all workers.

## 12. Zone sizing and performance impact

`zone` uses shared memory, so sizing is part of Nginx resource planning. However, no single value like **64k** or **128k** fits every backend count, version, and feature set.

### 12.1. What does the memory region store?

Conceptually, a shared upstream zone holds metadata representing the server group and associated runtime state. Requirements vary with:

- Number of declared or resolved servers and peer addresses.
- Number of upstream groups sharing a resource.
- Active state fields and algorithms in use.
- Runtime/dynamic features enabled in your Nginx version.
- Membership churn or other config features.

`zone` **does not** buffer request or response bodies. Do not calculate zone size by multiplying upload file sizes by connection counts.

### 12.2. Signs a zone is too small

If capacity is insufficient, **nginx -t**, startup/reload, or a dynamic feature can fail with shared memory allocation errors. Read the exact message, check peer count and enabled features, increase size sensibly, and re-test.

Do not blindly inflate every zone to huge sizes “just in case”: shared memory is a system resource, and resizing zones can affect reloads and deployments.

### 12.3. Does zone make every request faster?

No such guarantee exists. Shared memory reduces state divergence across workers in certain cases, yet shared state access incurs synchronization overhead. Actual impact depends on:

- Worker count.
- Upstream connection volume and request duration skew.
- Algorithm (`least_conn`, round robin, `ip_hash`, etc.).
- Frequency of backend failures or membership changes.
- How performance and traffic distribution are measured.

Observe **p95/p99 latency**, 5xx rates, active connections per backend, Nginx/backend CPU, and real traffic; never judge `zone` solely by throughput in one test.

## 13. Lab: comparing an upstream group with zone vs. without zone

This lab sets up **one Nginx instance** with multiple workers, two HTTP echo backends, and **two upstream groups** pointing to the same backend pair—one with `zone`, one without `zone`. The goal is inspecting configuration, routing, and logs before running multi-connection concurrency tests.

Assume ports **8080**, **9001**, and **9002** are free and log paths are writable by Nginx. Use this strictly in a lab environment—**never deploy directly to production**.

### 13.1. Complete configuration

~~~nginx
worker_processes 4;

events {
    worker_connections 2048;
}

http {
    log_format upstream_lab
        'remote=$remote_addr request="$request" '
        'status=$status upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect_time="$upstream_connect_time" '
        'response_time="$upstream_response_time" '
        'request_time=$request_time';

    # Group 1: uses a shared zone.
    upstream shared_nodes {
        zone shared_nodes 128k;
        least_conn;

        server 127.0.0.1:9001 max_conns=10
               max_fails=2 fail_timeout=10s;
        server 127.0.0.1:9002 max_conns=10
               max_fails=2 fail_timeout=10s;
    }

    # Group 2: omits zone, for comparison.
    upstream local_nodes {
        least_conn;

        server 127.0.0.1:9001 max_conns=10
               max_fails=2 fail_timeout=10s;
        server 127.0.0.1:9002 max_conns=10
               max_fails=2 fail_timeout=10s;
    }

    server {
        listen 127.0.0.1:8080;
        server_name balancing.lab.test;
        access_log /var/log/nginx/upstream-lab.log upstream_lab;

        location = /health {
            default_type text/plain;
            return 200 "proxy-ok";
        }

        # With proxy_pass ending in "/", the /shared/ prefix is stripped.
        location /shared/ {
            proxy_set_header Host $host;
            proxy_pass http://shared_nodes/;
        }

        # Likewise, the /local/ prefix is stripped.
        location /local/ {
            proxy_set_header Host $host;
            proxy_pass http://local_nodes/;
        }
    }

    # Simulated Backend 1 using Nginx.
    server {
        listen 127.0.0.1:9001;
        server_name backend-one.lab.test;

        location = /whoami {
            default_type text/plain;
            return 200 "backend=app-1\n";
        }
    }

    # Simulated Backend 2 using Nginx.
    server {
        listen 127.0.0.1:9002;
        server_name backend-two.lab.test;

        location = /whoami {
            default_type text/plain;
            return 200 "backend=app-2\n";
        }
    }
}
~~~

Explanation:

- **worker_processes 4** intentionally runs four workers to highlight sharing scope. Ensure your lab host has enough resources; this is not a blanket recommendation of four workers for every machine.
- **shared_nodes** uses **zone shared_nodes 128k**.
- **local_nodes** omits `zone`.
- Both groups use **least_conn** and **max_conns=10** for a clean comparison baseline.
- **/shared/whoami** and **/local/whoami** both forward to backends as **/whoami**, because **proxy_pass .../** strips the outer prefix.
- Both backends are simulated by servers returning distinct IDs. Because everything runs on one host inside one Nginx process, this lab illustrates principles rather than real hardware failures or independent backend CPU load.

### 13.2. Basic verification steps

~~~bash
# Validate syntax before reloading.
sudo nginx -t

# Inspect effective configuration, including includes.
sudo nginx -T

# Reload only after validation succeeds.
sudo nginx -s reload

# Nginx direct health response.
curl -i -H 'Host: balancing.lab.test' \
  http://127.0.0.1:8080/health

# Access via group with zone.
curl -i -H 'Host: balancing.lab.test' \
  http://127.0.0.1:8080/shared/whoami

# Access via group without zone.
curl -i -H 'Host: balancing.lab.test' \
  http://127.0.0.1:8080/local/whoami
~~~

Both branches can return **backend=app-1** or **backend=app-2**. **You cannot tell from one response whether state is shared.** First confirm both groups are properly declared, Nginx loaded the config cleanly, and logs record upstream addresses clearly.

### 13.3. Sending multiple requests and reading logs

~~~bash
# Loop requests to observe backend selection (not a benchmark).
for i in 1 2 3 4 5 6 7 8; do
  curl -sS -H 'Host: balancing.lab.test' \
    http://127.0.0.1:8080/shared/whoami
  echo
done

# Compare against the group without zone.
for i in 1 2 3 4 5 6 7 8; do
  curl -sS -H 'Host: balancing.lab.test' \
    http://127.0.0.1:8080/local/whoami
  echo
done

# Tail which upstreams were actually picked.
sudo tail -f /var/log/nginx/upstream-lab.log
~~~

**Results of these sequential commands cannot prove `max_conns` differences across workers**: each echo request finishes too fast for workers to hold simultaneous active connections. Do not conclude `zone` has no effect simply because selection counts for app-1 and app-2 look similar.

### 13.4. Testing under concurrent load

To measure the impact of **least_conn/max_conns**, you need real backends with an endpoint that holds requests long enough or executes slow work. Then:

1. Send concurrent traffic through **/shared/** and **/local/** in two separate runs so the groups do not interfere with each other.
2. Measure active upstream connections at the backends and per-node request/error rates.
3. Keep worker count, concurrency, and request payload identical across runs.
4. Compare connection counts/timestamps hitting **max_conns** per worker vs. instance total, remembering idle keepalive can push raw sockets above the active cap.
5. Compare error/retry rates and latency to observe the cost or benefit of shared state.

If using a load generator, run it only against controlled lab targets and ramp up gradually to avoid exhausting host resources. Never simulate backend failures by killing critical processes on user-facing machines.

### 13.5. Simulating a backend failure safely

With standalone test backends, you can intentionally stop one or make it unavailable per plan. Watch **$upstream_addr**, **$upstream_status**, and error logs to observe how Nginx fails over to the remaining backend.

In the single-instance echo lab above, **stopping Nginx kills both the proxy and both mock backends**, making it meaningless as a failover test. To test individual backend outages, run two separate backend processes or an isolated, controlled container lab.

## 14. Observing upstream state and the limits of logging

A log format supporting distribution checks:

~~~nginx
http {
    log_format upstream_observe
        'client=$remote_addr '
        'request="$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_header="$upstream_header_time" '
        'upstream_response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/upstream-observe.log upstream_observe;
}
~~~

Variables:

| Variable | What is it used for? |
| --- | --- |
| **$upstream_addr** | Identifies which backend(s) were tried or chosen; may contain multiple addresses on retries. |
| **$upstream_status** | HTTP status received from upstream; may hold multiple values. |
| **$upstream_connect_time** | Time spent establishing the upstream connection as measured by Nginx. |
| **$upstream_header_time** | Time associated with receiving upstream response headers. |
| **$upstream_response_time** | Time associated with receiving the upstream response. |
| **$request_time** | Total request processing time at Nginx. |
| **$remote_addr** | Client IP Nginx uses, possibly updated by RealIP. |
| **$status** | Final status Nginx returned to the client. |

These variables help **infer behavior**, yet access logs **are not an interface dumping every field inside a shared zone**. For example, **$upstream_addr** reveals which server was tried, yet cannot directly report total active-connection counters at every instant.

**stub_status** (if enabled/configured) exposes overall Nginx connection metrics and should not be confused with an API showing per-peer upstream health or active counts. Different editions and observability add-ons expose varying upstream telemetry.

To verify whether `zone` reduced state skew, combine **access logs, error logs, backend metrics, concurrency, and test methodology**—never a single Nginx log line.

### 14.1. Selective logging

Avoid logging full `Authorization` headers, cookies, or request bodies during testing. IP addresses can constitute personal data. Apply retention limits, access controls, and anonymization compliant with system policies.

## 15. Common errors and troubleshooting

| Symptom | Possible cause | Check steps |
| --- | --- | --- |
| **"zone" directive is not allowed here** | `zone` placed outside `upstream` or wrong module/context | Move `zone` inside `upstream` under `http`, run **nginx -t**. |
| Nginx reports shared memory allocation error | Zone too small, insufficient system memory, or incompatible options | Read exact error, check peer/feature count and zone size. |
| Added `zone` yet distribution stays skewed | Algorithm ignores real load, unequal backends, NAT, long requests | Measure requests/connections per node and selection criteria. |
| Expected **max_conns** 20 yet see > 20 TCP sockets | Idle keepalive connections, multiple instances, or confusing active vs. total | Count active vs. idle per worker and instance; check logs and backend. |
| Without `zone`, connection limit multiplies per worker | `max_conns` enforced separately per worker | Check worker count, active connections, and upstream config. |
| Backend failing yet some requests still hit it | Passive failures below threshold, unshared state, timing | Check **max_fails**, **fail_timeout**, **proxy_next_upstream**, upstream logs. |
| Added `zone` yet no periodic HTTP health checks happen | `zone` does not enable active health checks | Verify edition/feature support and deploy proper monitoring. |
| Increasing `zone` size does not refresh DNS IPs | `zone` is not a DNS resolver | Check hostname resolution and version support for **resolve/resolver**. |
| Two Nginx pods share zone name yet pick different peers | Shared zone scope is per instance | Compare each pod's state/logs; never assume cluster sync. |
| Error/connection counts reset after restart | Runtime memory is not persistent storage | Check restart/reload timestamps and rely on external monitoring. |
| User sessions lost when switching nodes | `zone` does not synchronize backend sessions | Use a shared session store or stateless design. |
| Long WebSockets/RPCs cause load skew | Connection counts miss RPC concurrency or CPU cost | Measure active connections, streams/RPCs, CPU, and backend load. |
| **nginx -t** passes yet proxy returns 502/504 | Syntax is valid, yet backends are down, DNS fails, or requests time out | Check error log, test backends directly, check upstream status. |

Ordered debugging workflow:

1. **Identify which Nginx instance** handles the request: pod/VM, listener, virtual host, and location.
2. **Inspect effective config** via **nginx -T**; verify `zone` sits inside the exact `upstream` referenced by `proxy_pass`.
3. **Check worker count** and active selection algorithm.
4. **Verify peers/backends**: addresses, reachability, timeouts, and health.
5. **Read access/error logs**: which backend was chosen, status, retries, and connection errors.
6. **Measure concurrency**: active connections per backend, request counts, and real CPU/load.
7. **Separate scopes**: shared across workers of one instance vs. multiple independent instances.
8. **Make controlled changes**, compare before/after metrics, and keep a rollback ready.

## 16. Exercises and self-check questions

### Exercise 1. Identifying what is shared

A system runs four Nginx workers, one upstream group with **zone app_pool 128k**, two backends A/B, and WebSocket traffic.

Classify each item below as **shared by the upstream zone**, **worker/connection-local**, or **application/other mechanism**:

- Active connection counts used for peer selection/limits.
- A specific open idle TCP keepalive socket.
- Passive peer failure statistics.
- User session in backend A's RAM.
- HTTP response body in proxy cache.
- An upgraded WebSocket connection currently held by worker 2.
- Configured weights and backend server list of the upstream group.

Explain why you cannot use an upstream zone to migrate an open WebSocket from worker 2 to worker 3.

### Exercise 2. Interpreting max_conns

Given:

~~~nginx
worker_processes 4;

events {
    worker_connections 1024;
}

http {
    upstream app_pool {
        server 127.0.0.1:3001 max_conns=15;
        server 127.0.0.1:3002 max_conns=15;
    }
}
~~~

1. Without `zone`, at what scope does **max_conns=15** apply?
2. If you add **zone app_pool 128k;**, how does the active connection limit scope change?
3. Why can total TCP sockets at the backend still exceed 15 when using upstream keepalive?
4. With two independent Nginx instances, does 15 automatically become a cluster-wide limit?

### Exercise 3. Observing least_conn

Three workers track active connections:

| Backend | Worker A | Worker B | Worker C |
| --- | ---: | ---: | ---: |
| app-1 | 7 | 2 | 1 |
| app-2 | 1 | 5 | 2 |

1. Compute total connections to app-1 and app-2.
2. If each worker sees only its own connections, how might A, B, and C choose differently?
3. With a shared zone and equal weights, which backend tends to be preferred?
4. Why can't connection count prove which backend definitely has lower CPU?

### Exercise 4. Passive vs. active health differences

Backend A stops listening on its TCP port while B remains healthy.

- With **max_fails=2 fail_timeout=10s**, when can Nginx consider A unavailable?
- What type of information does `zone` share across workers?
- Does `zone` automatically send periodic `GET /health` probes?
- Why does an application HTTP 404 not mean the peer gets marked failed?
- When A recovers, why must you still watch responses and business data?

### Exercise 5. Multiple pods and backend replacement

Two Nginx pods both declare **zone app_pool 128k** pointing to the same backends. When app-1 fails, pod A hits errors first while pod B has seen no failing requests yet.

1. Why doesn't pod A's zone directly update pod B's zone?
2. What is needed to observe cluster-wide health?
3. If the app keeps sessions in backend RAM, does `zone` fix session loss on failover?
4. During a rolling update of both pods, which metrics should you verify before declaring stability?

### Quick review questions

1. Where is the **zone** directive placed in an Nginx HTTP config?
2. Does **zone app_pool 128k;** require the zone name to match the upstream name?
3. Is `zone` used to buffer full request/response bodies or to store upstream state?
4. Without `zone`, is **max_conns** usually counted per worker or per instance?
5. With `zone`, does **max_conns** cap all idle keepalive sockets?
6. Does **least_conn** automatically measure backend CPU?
7. Are **max_fails/fail_timeout** passive failure tracking or active health checks?
8. Does `zone` automatically refresh DNS when backend DNS records change?
9. Do two Nginx containers with the same zone name share state over the network?
10. Do user sessions live inside an upstream zone?
11. Why isn't **$upstream_addr** in access logs sufficient to prove all workers accurately share counters?
12. Why run **nginx -t** before reloading and monitor errors after changes?

## 17. Key takeaways

- **zone** is declared inside **upstream** to create a shared memory region for **backend group configuration and runtime state** across workers of **one Nginx instance**.
- For **least_conn** and upstream counters/limits, a shared zone lets workers decide from shared state rather than isolated per-worker views.
- Without `zone`, **max_conns** typically caps **active connections per worker**; with `zone`, active connection limits are coordinated across workers. **Idle keepalive connections** and multiple instances can still push raw TCP sockets above this number.
- **max_fails/fail_timeout** govern passive request-time failures. **Zone does not perform active health checks** or guarantee catching all business-logic errors.
- `zone` **does not share application sessions, individual keepalive sockets, open WebSockets, or response caches**, nor does it sync across separate Nginx pods/VMs.
- **Reloads/restarts, backend changes, runtime DNS, and retry policies** must be handled as separate operational concerns. Upstream shared memory is not a durable database.
- Verify configurations via **nginx -t, nginx -T, access/error logs, per-backend active connections, latency, and error rates**; draw conclusions only after suitable concurrency testing.
