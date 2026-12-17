# Counter Sharing Boundaries Between Workers and Across Nginx Instances

## 1. Why Must You Understand Where Counters Are Shared?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. Extensions cover caching, WebSockets, gRPC, access control, rate limiting, logging, and diagnostics. Rate limiting protects backends from bursts and overly dense requests, yet a policy's effectiveness depends on where counter state lives.

A rate-limit configuration may look identical on every machine, yet that does not mean every machine shares a single counter. Nginx has two critical boundaries:

- **Between workers of the same Nginx instance:** shared memory zones allow workers to share state.
- **Between different Nginx instances:** each instance has its own memory space. Nginx Open Source does not automatically share counters across multiple machines or containers merely because zone names match.

```text
          One Nginx instance
     +---------------------------+
     |       Shared zone         |
     |     per_ip: 10m           |
     |       counter A           |
     +-------------+-------------+
                   |
          +--------+--------+
          |        |        |
        Worker 1 Worker 2 Worker 3
          |        |        |
          +--------+--------+
                   |
                 Clients


        Two independent Nginx instances

   NGINX A                         NGINX B
+----------------+             +----------------+
| Shared zone A  |             | Shared zone B  |
| counter A      |             | counter B      |
|                |             |                |
| Worker 1..N    |             | Worker 1..N    |
+----------------+             +----------------+
        |                              |
        +---------- Backend -----------+
```

If a client is distributed across multiple independent instances, each instance can grant its own burst allowance. Effective total traffic can thus exceed the configured limit on a single machine. This lesson explains that boundary, ways to synchronize state, and how to test so you never confuse local limits with cluster-wide quotas.

After this lesson, learners can:

1. Explain the role of shared memory zones in `limit_req` and `limit_conn`.
2. Distinguish state shared across workers from state across multiple Nginx instances.
3. Predict the impact of load balancing, sticky sessions, and failover on counters.
4. Configure keys, zones, rates, bursts, and `limit_req` in the right contexts.
5. Determine when NGINX Plus zone synchronization is needed.
6. Design centralized rate limiting with an API gateway or a service using a shared state store.
7. Choose keys by IP, API key, user, or tenant without trusting spoofable client data.
8. Monitor limit statuses, logs, latency, and zone capacity.
9. Test two independent Nginx instances and explain why total quota differs from one global counter.

## 2. Where Does Nginx Rate Limiting Store State?

### 2.1. limit_req_zone Creates a Shared Memory Zone

The **limit_req_zone** directive defines the key, shared memory area, and rate for the request-limiting algorithm. Example:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:10m
        rate=10r/s;
}
```

Components:

- **$binary_remote_addr:** key identifying the client by IP address in binary form.
- **zone=per_ip:10m:** creates a shared memory zone named `per_ip` with a size of 10 MB.
- **rate=10r/s:** sets an average rate of 10 requests per second per key.

This zone is accessed jointly by workers of the same Nginx instance. One request handled by worker 1 and the next handled by worker 3 still update the same state for the corresponding key.

Without declaring a zone, Nginx has no shared state area for `limit_req` to reference. Counters are not local variables duplicated per worker.

### 2.2. limit_req References a Zone

Example:

```nginx
server {
    listen 8080;

    location /api/ {
        limit_req zone=per_ip burst=20 nodelay;
        proxy_pass http://app_backend;
    }
}
```

The **limit_req** directive uses a zone created in the HTTP context to enforce limits on requests entering the location. `limit_req` can be placed in `http`, `server`, or `location` context.

One zone can be referenced by multiple locations. When sharing a zone, those locations share per-key state within the same instance. Thus, if each route needs its own budget, create separate zones; if you want traffic across multiple routes to accumulate under the same key, share a zone.

### 2.3. Leaky Bucket Algorithm

Nginx `limit_req` uses the leaky bucket algorithm to throttle requests to an average rate while allowing bounded bursts.

- **rate** sets the average pace.
- **burst** sets the amount of over-rate requests accepted into the logical queue.
- **nodelay** allows requests in burst to be processed immediately instead of waiting to be paced down to rate.
- Requests exceeding bucket capacity are rejected.

Example:

```nginx
limit_req_zone $binary_remote_addr
    zone=per_ip:10m
    rate=5r/s;

server {
    location /api/ {
        limit_req zone=per_ip burst=10 nodelay;
        limit_req_status 429;
    }
}
```

`nodelay` does not erase accumulated excess in the counter. Subsequent arriving requests remain affected by bucket state until the bucket drains excess at the configured rate.

Without `nodelay`, over-rate requests can be delayed to follow the processing pace. That lowers forwarding speed yet holds requests waiting inside Nginx; weigh timeouts and concurrency carefully.

### 2.4. limit_conn Also Uses Shared Memory Zones

**limit_conn_zone** creates a zone to track concurrent connections per key:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=conn_per_ip:10m;
}
```

Apply:

```nginx
location /downloads/ {
    limit_conn conn_per_ip 5;
}
```

`limit_conn` zones are likewise shared among workers within the same instance. However, `limit_conn` counts concurrent connections per module semantics, not requests per second. According to Nginx documentation, with HTTP/2 and SPDY, each concurrent request is counted as a separate connection for this limit. Distinguish TCP connection counts from concurrent request counts when choosing thresholds.

### 2.5. Distinguishing Limit Types

| Mechanism | What Does It Count? | What Does the Zone Do? |
| --- | --- | --- |
| `limit_req_zone` + `limit_req` | Request rate per key | Shares rate state across workers |
| `limit_conn_zone` + `limit_conn` | Concurrent connections per key | Shares connection state across workers |
| `limit_rate` | Response transfer speed for one request | Not a global request counter |
| `limit_rate_after` | Data threshold before transfer speed limiting begins | Not a request quota |
| API quota service | Requests/operations per business policy | Can use a centralized store across multiple gateways |

## 3. Boundary Between Workers of One Nginx Instance

### 3.1. One Zone, Many Workers

When Nginx starts, the master process spawns and manages worker processes. The shared memory zone is mapped so workers access the same state region.

```text
                 Master process
                       |
                Shared memory zone
                 key = client IP
                       |
        +--------------+--------------+
        |              |              |
     Worker 1       Worker 2       Worker 3
        |              |              |
        +--------------+--------------+
                       |
              Same rate-limit state
```

If the key is client A's IP, every worker reads and updates the exact same state for that IP. Increasing worker count does not multiply a `10r/s` budget into `30r/s`.

### 3.2. Why Use Zones Instead of Per-Worker Variables?

If each worker kept its own counter, a client could hit multiple workers and receive multiple independent budgets. Shared zones solve that within the scope of one Nginx instance.

Do not assume all state in Nginx is automatically shared. Only modules/directives designed to use shared memory zones have these semantics. Request variables, worker variables, or non-zone caches can have different lifecycles.

### 3.3. Multiple Locations Sharing One Zone

For example, a client might call both `/login` and `/search`:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api_per_ip:10m
        rate=20r/s;

    server {
        location /login {
            limit_req zone=api_per_ip burst=5;
        }

        location /search {
            limit_req zone=api_per_ip burst=5;
        }
    }
}
```

Both locations reference the same zone and thus consume state under the same key. If separate budgets are needed for login and search, declare two distinct zones with suitable rates and bursts.

Multiple zones can be applied in one location to check multiple dimensions—such as per-IP and aggregate virtual-host limits. Requests must satisfy all configured limits.

### 3.4. Zone Capacity and Key Counts

Zones must store state for every key seen. Zone size determines how many states can be tracked; per-record cost depends on data structures and platform.

When a zone nears full:

- Increasing unique IPs/API keys/tenants increases record counts.
- Very high-cardinality keys can pressure shared memory.
- Nginx has a mechanism to evict old states when freeing space.
- If a new state still cannot be created after memory reclamation, requests may fail with errors.

Do not pick sizes solely from sample MB numbers. Estimate active key counts, check logs, and monitor zones under real load. Avoid full URIs or client-controlled random values as keys because cardinality can grow without bound.

### 3.5. Identical Zone Names Do Not Mean Shared Memory Across Hosts

A zone name is a configuration identifier scoped to an Nginx instance. Two machines both declaring:

```nginx
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
```

do not automatically share 10 MB of memory. Each Nginx process instance creates its own shared memory.

The same holds true for two separate Nginx containers, two pods, two VMs, or two independent master processes—even when running on the same host and reading the same config file.

## 4. What Happens When There Are Multiple Nginx Instances?

### 4.1. Each Instance Has Its Own Counter

Suppose a system has two Nginx nodes behind a load balancer:

```text
                  Client A
                     |
                     v
              External Load Balancer
                 /           \
                v             v
           NGINX A         NGINX B
          zone A           zone B
          10r/s             10r/s
                \             /
                 v           v
                 Application
```

If Nginx A and B use independent zones, Client A gets one counter at A and another counter at B.

The load balancer merely picks which node handles a request. It does not merge shared memory zones across nodes.

### 4.2. Example of Budgets Multiplying

Suppose each node sets `10r/s` for the same IP:

| Nginx Nodes | Configured Rate per Node | Nominal Total Capacity if Split Evenly |
| --- | ---: | ---: |
| 1 | 10r/s | 10r/s |
| 2 | 10r/s | roughly 20r/s |
| 3 | 10r/s | roughly 30r/s |
| 4 | 10r/s | roughly 40r/s |

This illustrates total local budgets, not an exact throughput guarantee. Burst, delay, distribution algorithms, latency, and bucket state make actual results vary.

If policy demands each user gets at most `10r/s` cluster-wide, configuring `10r/s` independently on four nodes does not meet that requirement.

### 4.3. Load Balancing Is Not State Synchronization

Round-robin, `least_conn`, IP hash, or consistent hash algorithms decide which upstream/node receives a request. They do not replicate `limit_req` counters.

For example:

- Round-robin can spread one client's requests across many Nginx nodes.
- IP hash can route the same IP to one node under steady conditions.
- Consistent hash can preserve affinity better when the node set changes.
- Failover or membership changes can send a client to another node with a fresh counter.

Stable routing can reduce how often a client splits counters, yet it never turns multiple independent zones into a single global counter.

### 4.4. Sticky Sessions Only Create Affinity

Sticky sessions or IP affinity can keep a client's requests hitting the same node most of the time. The client then usually encounters one local counter rather than many counters.

However:

- Clients can change IPs or networks.
- NAT can group many users under one IP.
- Load balancers can fail over.
- Nodes can be replaced or restarted.
- A client can have multiple access paths.
- Traffic can traverse multiple clusters or regions.

Sticky sessions are not a cluster-wide quota mechanism. Never rely on them for regulatory, billing, or strictly accurate quotas.

### 4.5. Scaling Out and Scaling In Alter the Budget

Adding nodes introduces fresh nodes with empty zones. Without state synchronization, clients can gain a new budget on the new node. Removing nodes discards counters living on those instances.

Consequently, autoscaling alters the effective aggregate rate limit as replica counts shift. This is why you must clearly specify whether a policy is:

- Per-node limit.
- Per-worker limit (not standard shared-zone usage).
- Instance-wide limit across one Nginx instance.
- Cluster-wide limit.
- Product-wide per-account or per-tenant quota.

## 5. Choosing the Right Key Before Discussing Sharing

### 5.1. IP-Based Limiting

Common example:

```nginx
limit_req_zone $binary_remote_addr
    zone=per_ip:10m
    rate=10r/s;
```

Using `$binary_remote_addr` usually saves memory over textual addresses. This fits protecting public endpoints when no trusted identity exists.

Drawbacks:

- Multiple users behind NAT share one IP.
- Mobile clients can change IPs.
- IPv6 privacy addresses can make one user appear under multiple addresses.
- A botnet with many IPs can distribute traffic.

### 5.2. Nginx Behind a Load Balancer

If Nginx receives connections from a load balancer, `$remote_addr` may be the load balancer's address rather than the client's. Configure the Real IP module and trust only identified proxies:

```nginx
http {
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=per_client:10m
        rate=10r/s;
}
```

The network range in the example is a placeholder. Replace it with the real CIDR of your trusted load balancer/proxy.

Never use `set_real_ip_from 0.0.0.0/0` or trust `X-Forwarded-For` from arbitrary clients. If clients can set this header themselves, they can spoof IPs and evade rate limits.

### 5.3. Limiting by API Key or User

Rate limiting by user/API key helps when accounts have distinct quotas. However, keys must be verified and normalized.

Never directly use a client-supplied header like `X-User-ID` as a trusted key. Clients can alter values to create fresh counters or impersonate other users.

Do not use raw bearer tokens as keys because tokens are secrets, can be long, and risk leaking credentials in configs/logs/diagnostics. When identity keys are needed, use a non-secret, stable, verified identifier.

### 5.4. Processing Order of auth_request and limit_req

An easily missed detail is Nginx phase ordering. `limit_req` runs in the `pre-access` phase, while `auth_request` makes decisions in the `access` phase. Thus, do not assume an identity variable assigned by `auth_request_set` is already populated when `limit_req` computes the key for that same request.

Nor should you take a client-sent user header and treat it as authenticated identity.

If post-auth per-account quotas are required, consider:

- A centralized rate-limit service invoked after authentication.
- An API gateway with an ordered authentication then authorization/quota pipeline.
- A trusted identity mechanism already present prior to the `pre-access` phase, explicitly designed and verified.
- Application or service layer enforcing per-account/per-tenant quotas.

### 5.5. Empty Keys and High-Cardinality Keys

Nginx does not count requests with empty keys in the zone. If a key comes from a variable that can be empty, requests may bypass limits unintentionally.

Cases to review:

- Optional headers that may be absent.
- Maps without a `default` returning empty strings.
- Unassigned identity variables.
- Routes lacking a tenant value.

Test empty-key cases and define explicit fallbacks. Never use keys carrying arbitrary client-generated data with unbounded unique values.

## 6. Configuring Rate Limits in a Single Instance

### 6.1. Zones by IP and by Virtual Host

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:10m
        rate=10r/s;

    limit_req_zone $server_name
        zone=per_vhost:1m
        rate=200r/s;

    server {
        listen 8080;
        server_name api.lab.test;

        location /api/ {
            limit_req zone=per_ip burst=20 nodelay;
            limit_req zone=per_vhost burst=100;
            limit_req_status 429;

            proxy_pass http://api_backend;
        }
    }
}
```

Zone `per_ip` shares per-client-IP state across workers. Zone `per_vhost` tracks total rate for the virtual host inside the instance. Both limits apply together to requests entering the location.

These remain two local counters within one Nginx instance. With four instances, each instance keeps its own `per_ip` and `per_vhost` unless synchronization or a centralized service exists.

### 6.2. Dry Run Mode

Before blocking for real, you can use:

```nginx
limit_req_dry_run on;
```

Dry run lets Nginx record over-threshold requests without executing `limit_req` delay/reject actions. This feature requires a supporting Nginx version; check documentation for your exact release.

Dry run helps estimate false positives and choose rate/burst. Do not treat it as complete protection because requests still pass upstream.

### 6.3. Choosing Status Codes and Logs

Example:

```nginx
limit_req_status 429;
limit_req_log_level notice;
```

`429 Too Many Requests` helps clients recognize they exceeded limits. You can emit `Retry-After` from the application or an appropriate policy response if the system knows when to retry; never hardcode an arbitrary fixed value for all keys.

### 6.4. Monitoring Rate Limit Status

You can include `$limit_req_status` in `log_format` on supporting releases:

```nginx
log_format rate_limit
    'remote=$remote_addr '
    'status=$status '
    'limit_status=$limit_req_status '
    'request="$request" '
    'request_time=$request_time '
    'request_id="$request_id"';

access_log /var/log/nginx/rate-limit.log rate_limit;
```

Common statuses include `PASSED`, `DELAYED`, `REJECTED`, and matching dry-run statuses. Check your version if the variable is unsupported.

Never log `Authorization`, `Cookie`, or raw API keys. Use request IDs and non-sensitive identities when correlation is needed.

## 7. Sharing Counters Across Multiple Nginx Nodes with NGINX Plus

### 7.1. Zone Synchronization

NGINX Plus provides **Zone Synchronization** to synchronize shared memory zone state across Nginx instances in a cluster. For rate limiting, you can use the `sync` parameter on zones when supported by version and modules.

Illustrative example:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:10m
        rate=10r/s
        sync;

    limit_conn_zone $binary_remote_addr
        zone=conn_per_ip:10m
        sync;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=per_ip burst=20 nodelay;
            limit_conn conn_per_ip 10;
            proxy_pass http://api_backend;
        }
    }
}
```

The `sync` parameter is an NGINX Plus feature, unavailable in Nginx Open Source. Check your release, subscription, Zone Synchronization module, and vendor cluster configuration guidelines before using it.

### 7.2. The zone_sync Channel Between Nodes

Zone Synchronization uses a cluster channel to exchange state updates. Illustrative stream structure example:

```nginx
stream {
    server {
        listen 10.0.0.11:12345;

        zone_sync;
        zone_sync_server 10.0.0.12:12345;
        zone_sync_server 10.0.0.13:12345;
    }
}
```

Each node must configure peers matching the topology. Addresses in the example are illustrative only. Read NGINX Plus documentation for your exact release regarding listen addresses, peer membership, TLS, firewalls, and `zone_sync` parameters.

Never expose the sync port to the Internet. Permit synchronization data exchange only among nodes on a trusted management/cluster network.

### 7.3. Synchronization Is Not an Instantaneous Global Atomic Counter

Zone sync propagates changes between nodes over the network. During propagation, network latency, node disconnects, or cluster membership shifts, nodes can temporarily observe differing states.

Therefore, do not treat zone synchronization as a cluster-wide atomic transaction for quotas requiring exact accounting. Measure sync lag, test network partitions, and verify node join/leave behavior per release docs.

For standard burst protection, zone sync can be helpful. For monetary quotas, purchase counts, transaction counts, or strictly exact caps, use an authoritative system with atomic operations and proper auditing.

### 7.4. Operational Prerequisites

Before deploying zone sync, verify:

- Nodes run NGINX Plus on compatible versions.
- Zones to synchronize share identical definitions, names, and appropriate sizes.
- Accurate cluster membership and peer addresses.
- Sync channel is network-restricted and protected.
- Monitoring for peer health, sync lag, and connection errors.
- Behavior when a node temporarily loses connectivity.
- Scenarios for node restarts, scale out, and scale in.
- A rollback plan if sync adds latency or introduces divergence.

Do not turn on `sync` for every zone by default. Sync only zones genuinely needing shared state and monitor network/CPU overhead.

## 8. Centralized Rate Limit Service for Nginx Open Source

### 8.1. When Cluster-Wide Quotas Are Needed

If running Nginx Open Source and needing a shared quota across multiple nodes, an external service can maintain centralized state.

```text
Client
  |
  v
Load Balancer
  |
  +------------------+
  |                  |
  v                  v
NGINX A            NGINX B
  |                  |
  +--------+---------+
           |
           v
    Rate Limit Service
           |
           v
    Shared atomic store
       Redis / DB
           |
           v
     Allow / Reject
           |
           v
     Application
```

Each Nginx node queries the rate limit service with an identified key. The service executes atomic operations against a shared state store and returns allow/reject or retry intervals.

### 8.2. Centralized Token Bucket

An implementation can use a token bucket in Redis or a store supporting atomic operations:

- Key identifies verified account, tenant, or API key.
- Bucket has a maximum capacity.
- Tokens replenish over time.
- Requests consume tokens.
- Lua scripts or atomic primitives update tokens and timestamps.
- TTL cleans up inactive keys.

Every node must call the same authoritative service with identical key normalization. If each node hits its own Redis or uses unsynchronized local caches, quotas fragment again.

### 8.3. Choosing Where to Enforce

Integration patterns:

- API gateway with a built-in quota service.
- Service mesh or ingress controller with a global rate-limit service.
- Auth/authorization service returning quota decisions alongside auth.
- Nginx querying an internal service via `auth_request` or an appropriate integration module.
- Application layer enforcing quotas inside business transactions.

Not every integration mechanism shares the same phase ordering. If `auth_request` and `limit_req` both participate, clarify when identity is authenticated and whether quota decisions occur before or after.

### 8.4. Trade-Offs of a Centralized Store

| Factor | Benefit | Cost/Risk |
| --- | --- | --- |
| Shared counter | One quota across multiple Nginx nodes | Adds a network hop and latency |
| Atomic update | Prevents two nodes from granting over-quota concurrently | Requires a store supporting atomic operations |
| Central policy | Dynamic rate changes per user/tenant | Service becomes a critical dependency |
| Shared visibility | Unified dashboards and auditing | Requires protecting data and access control |
| Consistency | More accurate quotas than local counters | Must handle timeouts, partitions, and retries |

### 8.5. Fail-Open or Fail-Closed?

When the quota service is unavailable:

- **Fail-closed:** reject requests because quota cannot be verified. Safer for resources/costs, yet lowers availability.
- **Fail-open:** allow requests to proceed. Keeps service available, yet risks exceeding quotas.
- **Degraded policy:** enforce a fallback local limit or permit only specific routes/tenants.

The choice depends on business consequences. For high-cost endpoints or financial actions, fail-open can introduce severe risk. For low-sensitivity public content, a degraded local limit can be acceptable if designed and monitored.

## 9. Comparing State-Sharing Strategies

| Strategy | Workers in One Instance | Multiple Instances | Consistency | Best Suited For |
| --- | --- | --- | --- | --- |
| Local `limit_req_zone` | Shared | Not auto-shared | Consistent within local zone | Burst protection at each Nginx node |
| Sticky session / IP affinity | Does not change zone | Does not share counters; sticks to node | Routing-dependent | Reducing client hopping across nodes |
| NGINX Plus zone sync | Shared | Zone-synchronized | Has propagation delay | Rate/connection state shared across NGINX Plus nodes |
| Central rate-limit service | Shared via service | Shared via store | Depends on atomic/consistency model | Cluster-wide user/tenant quotas |
| Application quota | Per implementation | Can share DB/store | Per business transaction | Limits needing exactness and auditing |

### 9.1. Choosing by Requirement

- Stop one IP from sending bursts to one Nginx instance: a local shared zone is usually enough.
- Multiple workers serving the same virtual host: one shared zone ensures quotas do not multiply per worker.
- Multiple NGINX Plus nodes needing state propagation: evaluate zone sync.
- Multiple Nginx Open Source nodes needing shared quotas: use a centralized rate-limit service/API gateway/shared store.
- Quotas by account, transaction count, or money: use an authoritative business system.
- Only shedding load per node: per-node limits can fit, provided rates account for replica counts and autoscaling.

## 10. Observability and Operations

### 10.1. Logging per Node

Each instance should record:

- Node/instance ID.
- Normalized or safely hashed client key.
- HTTP status.
- `limit_req_status`.
- Request URI with sensitive query parameters stripped if needed.
- Request time.
- Request ID.
- Zone/policy version.

Never log raw tokens, cookies, or API keys. If user correlation is needed, use verified subject IDs or controlled hashes.

### 10.2. Metrics to Monitor

- `PASSED`, `DELAYED`, and `REJECTED` requests.
- 429 ratios per route and per node.
- Total request rate and per-instance rate.
- Active key counts and shared memory zone pressure.
- CPU/worker load.
- Delay time and upstream latency.
- Request count to the rate-limit service.
- Rate-limit service latency/error rate.
- Zone sync peer health and sync lag if using NGINX Plus.
- Node join/leave and failover events.

One node showing a much higher `REJECTED` rate than others can signal load imbalance or unexpected client affinity.

### 10.3. Distinguishing Local Limits from Global Quotas in Dashboards

Name metrics clearly:

- `nginx_local_rate_limit_rejected`
- `cluster_rate_limit_rejected`
- `account_quota_rejected`

Metric names must reflect counter scope. Merging counts from multiple nodes and labeling them a global quota can mislead dashboards into implying a single shared budget was enforced.

### 10.4. Checking Live Configuration

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V 2>&1
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/rate-limit.log
```

Log paths depend on configuration. `nginx -T` can reveal hostnames, internal addresses, and sensitive configurations; sanitize before sharing.

## 11. Lab A: Proving Workers Share Counters

The lab uses one Nginx instance with multiple workers. Requests with the same key are handled by different workers yet hit the same shared zone.

### 11.1. Nginx Configuration

Create `nginx.conf`:

```nginx
worker_processes 4;

events {
    worker_connections 1024;
}

http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:1m
        rate=1r/s;

    server {
        listen 127.0.0.1:18086;
        server_name local-limit.lab.test;

        location / {
            limit_req zone=per_ip burst=2 nodelay;
            limit_req_status 429;

            add_header X-Limit-Node local always;
            return 200 "served by local Nginx instance\n";
        }
    }
}
```

Zone `per_ip` is shared among all four workers of the same master process. Regardless of which worker receives a request, the client's key updates the same zone.

### 11.2. Validate and Run

```bash
nginx -t -c ./nginx.conf
nginx -c ./nginx.conf
```

If Nginx needs a custom lab prefix, pass `-p` with the lab directory you created. Never overwrite production configs.

Send rapid requests:

```bash
for i in 1 2 3 4 5 6; do
  curl --noproxy '*' -s -o /dev/null \
    -w '%{http_code}\n' \
    http://127.0.0.1:18086/
done
```

With rate `1r/s` and burst `2`, the first few requests may be accepted immediately; requests exceeding the bucket receive 429. Exact counts depend on send timing and bucket state.

### 11.3. Explaining Results

If each worker had its own counter, requests spread across four workers could obtain multiple independent bursts. In practice, all workers share zone `per_ip`, so overall behavior is governed by one per-key state.

Wait for the bucket to recover and retry:

```bash
sleep 4
curl --noproxy '*' -i http://127.0.0.1:18086/
```

Expected: request is accepted once bucket state drains down.

## 12. Lab B: Two Nginx Instances Have Independent Counters

The lab uses Docker Compose to run two separate Nginx containers. Both instances share the same configuration file, yet each container has its own shared memory zone.

### 12.1. Create nginx.conf

```nginx
worker_processes 4;

events {
    worker_connections 1024;
}

http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:1m
        rate=1r/s;

    server {
        listen 80;
        server_name _;

        location / {
            limit_req zone=per_ip burst=2 nodelay;
            limit_req_status 429;
            return 200 "served\n";
        }
    }
}
```

Both instances use a zone named `per_ip`. Identical names have meaning only inside each individual instance.

### 12.2. Create compose.yaml

```yaml
services:
  nginx-a:
    image: nginx:1.28.0
    container_name: nginx-rate-a
    ports:
      - "18086:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro

  nginx-b:
    image: nginx:1.28.0
    container_name: nginx-rate-b
    ports:
      - "18087:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

In real environments, pin images to tested versions and digests. The lab uses an illustrative tag; you may substitute an organization-approved Nginx image.

### 12.3. Start Both Instances

```bash
docker compose up -d
docker compose ps
docker exec nginx-rate-a nginx -t
docker exec nginx-rate-b nginx -t
```

The two containers have separate master processes, worker processes, and shared memory. There is no zone synchronization in this setup.

### 12.4. Send Burst to Node A

```bash
for i in 1 2 3 4 5 6; do
  curl --noproxy '*' -s -o /dev/null \
    -w '%{http_code}\n' \
    http://127.0.0.1:18086/
done
```

Observe accepted requests and 429s when exceeding Node A's burst/rate.

### 12.5. Send Burst to Node B Immediately Afterward

```bash
for i in 1 2 3 4 5 6; do
  curl --noproxy '*' -s -o /dev/null \
    -w '%{http_code}\n' \
    http://127.0.0.1:18087/
done
```

Node B has its own zone, so Node A's state is not automatically applied on B. B can grant its own burst for the same key.

This proves two Nginx instances do not share a counter merely by having the same zone name and config file.

### 12.6. Observe and Clean Up Lab

```bash
docker logs nginx-rate-a
docker logs nginx-rate-b
docker compose down
```

If detailed logs are needed, add `access_log` and `log_format` to the lab config. Clean up containers after testing; never run lab configs on production ports.

## 13. Testing Scale and Failover Scenarios

### 13.1. Load Balancer Distributing Requests

Send requests through a load balancer sitting in front of two nodes. Track which node handles each request. If a client traverses both nodes, each node keeps a separate counter and can permit additional bursts.

Do not inspect only total HTTP 429 counts. Log node IDs to see which instance handled each request.

### 13.2. Sticky Sessions

Enable IP affinity on the load balancer and repeat the test. You may see the client typically consume only one node's counter. Then simulate failover to the remaining node: the new node holds a different local state.

Conclusion: affinity reduces counter fragmentation under steady conditions, yet does not replace state synchronization.

### 13.3. Adding a Replica

Add a new Nginx instance with an empty local zone. Route traffic to the new node and observe that clients can receive a fresh burst. Autoscaling can therefore increase the total local budget.

### 13.4. Node Disconnection

With zone sync or an external store, test disconnecting a node from the synchronization mechanism in staging. Observe:

- Does the node continue serving requests?
- Do counters become stale?
- When connectivity recovers, how is state reconciled?
- Can bursts exceed limits during a partition?
- Do alerts detect sync lag or store outages?

Never run network partition tests in production without a controlled impact plan.

## 14. Diagnosing Common Issues

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Total requests exceed configured rate when scaling nodes | Each node has its own local zone | Log node ID, compare per-instance counters |
| Many workers yet rate is not multiplied | Shared zone works properly | Confirm locations reference the same zone |
| Client receives 429 despite low total traffic | Merged keys, NAT, or overly small burst | Inspect key, remote address, and burst |
| Client evades limits by changing headers | Key uses untrusted header | Verify Real IP/identity and key source |
| One node rejects more than another | Load imbalance or affinity | Per-node metrics and upstream distribution |
| Client gets a fresh burst after failover | Target node has different local counter | Check stickiness and zone sync |
| Zone fills or many keys evicted | High cardinality or undersized zone | Check key design and shared memory size |
| Dry run does not block requests | Expected behavior | `limit_req_dry_run` |
| `limit_req` inactive in location | Wrong context or zone name | `nginx -T` and error log |
| Zone sync inactive | Missing `sync` parameter, module, peers, or network | NGINX Plus version, `zone_sync` status, firewall |
| Nodes make differing decisions near threshold | Sync propagation delay or partition | Sync lag, peer health, and request timing |
| User quota inaccurate | Key unauthenticated or auth phase runs after `limit_req` | Check request phases and identity source |
| Backend still receives over-threshold requests | Route lacks `limit_req` or dry run is on | Location selection, config dump, and status |
| Redis/global limiter times out | External service or store unhealthy | Latency, timeout, connection pool, fail policy |

### 14.1. Investigation Procedure

1. Clarify whether the policy is per-worker, per-instance, or global cluster.
2. Identify the key and where it is generated.
3. Confirm the zone is declared and referenced accurately.
4. Use `nginx -T` to inspect effective configuration.
5. Log node ID to identify which instance served each request.
6. Correlate limit status and HTTP status.
7. Check load balancer, affinity, and failover behavior.
8. If using NGINX Plus, check the `sync` parameter, peer state, and sync lag.
9. If using an external store, check atomic operations, latency, and fail policy.
10. Check cardinality, zone size, and logs on state allocation errors.

### 14.2. Inspection Commands

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V 2>&1
sudo tail -n 100 /var/log/nginx/rate-limit.log
sudo tail -n 100 /var/log/nginx/error.log
docker compose ps
docker logs nginx-rate-a
docker logs nginx-rate-b
```

Log paths depend on configuration. Never expose raw API keys, tokens, or cookies in logs.

## 15. Policy Design Principles

### 15.1. Name Policies by Scope

Choose names expressing boundaries clearly:

- `per_ip_local`: per-IP limit within one Nginx instance.
- `per_vhost_local`: aggregate virtual host limit within one instance.
- `per_account_global`: cluster-wide per-account quota managed by a centralized service.

Never put `global` in the name of a local zone. Clear naming helps operations avoid false assumptions about scope.

### 15.2. Calculate Total Budget When Scaling

If a local limit is `R` and there are `N` independent nodes, the nominal aggregate budget can approach `N × R` under even traffic distribution. Setting lower local limits to guard each node can be useful, yet does not replace cluster-wide quotas.

### 15.3. Separate Guardrails from Business Quotas

Use Nginx local rate limits to protect workers, connections, and upstreams from bursts. Use a quota service/application to enforce business limits like SMS sends, resource creation, payments, or plan-tiered API calls.

Both layers can operate together: local limits protect infrastructure; global quotas enforce account policies.

### 15.4. Define Fail Policies Before Incidents Happen

For each mechanism, document:

- What happens when a local zone fills up?
- When zone sync loses connectivity, how does a node proceed?
- When a Redis/API limiter times out, fail-open or fail-closed?
- Is there a local fallback limit?
- Who receives alerts?
- To what scope can a policy be temporarily disabled?
- How are requests permitted in degraded mode audited?

### 15.5. Verify Post-Deploy

After modifying rate policies or replica counts:

- Compare 429s before/after.
- Compare per-node and cluster-wide request rates.
- Check NAT clients and proxy IPs.
- Check peak-hour bursts.
- Measure latency added by delays or external limiters.
- Test failover and node replacement.
- Confirm global quotas remain accurate after scale out/in.

## 16. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Each worker has its own counter | Workers in the same instance share the shared memory zone |
| Identical zone names on two hosts mean shared counters | Zone names do not share memory across instances |
| Raising `worker_processes` raises the rate limit | No, workers share the zone |
| Round-robin auto-syncs counters | False, it only distributes requests |
| IP hash guarantees cluster-wide quotas | False, it creates affinity only and can shift nodes on failover |
| Sticky sessions replace zone sync | False, state remains local |
| Nginx Open Source auto-syncs `limit_req` zones across hosts | False, requires external sync/services or appropriate NGINX Plus features |
| NGINX Plus zone sync is a global atomic transaction | Do not assume that; propagation and network delays still apply |
| `limit_conn` and `limit_req` both measure request rate | False, one tracks concurrent connections, the other request rate |
| `$http_x_user_id` is a safe key | False if clients can set the header themselves |
| `auth_request_set` is always ready for `limit_req` on the same request | False, `limit_req` runs in `pre-access` before `auth_request`'s `access` phase |
| Empty keys still count in the zone | Requests with empty keys are not counted |
| Smaller zones are always better | Undersized zones may fail to track active keys |
| Per-node `10r/s` means global `10r/s` | False when multiple nodes maintain independent counters |
| Local rate limits replace business quotas | False, business quotas need appropriate state and policy |

## 17. Practice Exercises

### Exercise 1 — Worker Boundary

One Nginx instance has 8 workers and one per-IP `limit_req_zone`. Explain why a client does not get 8x the rate-limit budget.

### Exercise 2 — Two Independent Instances

Two Nginx nodes both declare zone `per_ip:10m` and rate `10r/s`. Describe what happens when a load balancer splits a single client's requests across both nodes.

### Exercise 3 — Sticky Sessions and Failover

Explain why IP affinity can make behavior look like a global limit under steady conditions yet fails to enforce the quota upon node failover.

### Exercise 4 — Key Design

Compare keys by IP, API key, user ID, and tenant ID. For each, list spoofing risks, NAT impacts, cardinality, and when identity becomes available in request phases.

### Exercise 5 — Zone Capacity

A public API sees many unique IP addresses over a short span. Explain how cardinality affects shared memory zones and how to choose appropriate sizing/TTL/cleanup strategies.

### Exercise 6 — NGINX Plus Zone Sync

Diagram two NGINX Plus nodes, configure a synced rate zone and `zone_sync` channel. List conditions to check when a peer disconnects.

### Exercise 7 — Centralized Rate Limiting

Design a token bucket service using Redis atomic operations to cap 100 requests/minute per account across three Nginx nodes. Describe timeout handling and key identity.

### Exercise 8 — Testing Local/Global

Use two Nginx containers in a lab. Send bursts to Node A then Node B. Record HTTP statuses and explain why Node B has its own budget.

### Exercise 9 — Observability and Alerting

Design a dashboard separating local rejections from global quota rejections. Propose alerts for abnormal per-node rejections, zone sync lag, and rate-limit service timeouts.

### Exercise 10 — Choosing Business Architecture

Pick solutions for three scenarios: blocking IP bot bursts, limiting API calls by user plan across regions, and capping payment transaction counts. Explain counter scopes and consistency requirements.

### Acceptance Criteria

- Accurately explain shared memory zones across workers.
- Distinguish local state per Nginx instance.
- Predict effects of round-robin, sticky sessions, scale out, and failover.
- Configure `limit_req_zone`, `limit_req`, and `limit_conn_zone` in correct contexts.
- Choose safe keys, avoiding spoofing and high key cardinality.
- Understand `pre-access`/`access` ordering when combining rate limits with `auth_request`.
- Distinguish local rate limits, NGINX Plus zone sync, and centralized rate-limit services.
- Understand consistency limits of network-based synchronization.
- Complete the two-independent-instances lab and inspect statuses.
- Design logging, monitoring, fail policies, and quotas matching business requirements.

## 18. Official References

- [NGINX HTTP Limit Req Module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): `limit_req_zone`, `limit_req`, burst, delay, dry run, and status.
- [NGINX HTTP Limit Conn Module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): `limit_conn_zone` and `limit_conn`.
- [NGINX Core Module — shared memory zones](https://nginx.org/en/docs/ngx_core_module.html): configuring shared memory areas and module contexts.
- [NGINX Plus — Zone Synchronization](https://docs.nginx.com/nginx/admin-guide/high-availability/zone_sync/): syncing shared memory zones across NGINX Plus instances.
- [NGINX Real IP Module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): determining client addresses behind trusted proxies.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): forwarding requests to upstreams.
- [Redis programmability](https://redis.io/docs/latest/develop/programmability/): executing atomic logic with server-side scripts/functions.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): defining HTTP 429 Too Many Requests.
