# Distinguishing Request Rate Limiting from Connection Limiting

An API can be overloaded in two different ways. A client might send a large number of requests in a short period even though each request completes quickly; or it might send only a few requests, each holding resources for a long time, causing many requests to coexist and exhaust processing capacity. Nginx provides two corresponding mechanisms: **request rate limiting** via the **limit_req** module and **concurrent request limiting** via the **limit_conn** module.

Both mechanisms help protect the backend, but they measure two different quantities. **limit_req** controls the request rate per identification key; **limit_conn** limits the number of concurrently processed requests for that key. Understanding the difference helps you choose the right policy and avoid configurations that reject legitimate users.

## 1. Two Types of Limits Solve Two Different Problems

| Criterion | Request Rate Limiting (limit_req) | Connection Limiting (limit_conn) |
|---|---|---|
| Controlled quantity | Number of requests over time | Number of concurrently processed requests |
| Question answered | How many requests may a client send within a time interval? | How many active requests may a client hold at the same time? |
| Nginx mechanism | Leaky bucket; can delay or reject requests exceeding the threshold | Counts requests currently being processed per key |
| Well suited for | Quota-limited APIs, login endpoints, search, OTP sending | Long-running endpoints, file transfers, heavy queries, streams, or requests waiting on the backend |
| Policy example | Average 5 requests/second, allowing short bursts | Maximum 20 concurrent requests per client address |
| Does not directly limit | Number of requests running simultaneously | Total number of requests in one second or one minute |

Consider two scenarios:

- A client sends 100 requests very quickly, each taking only a few milliseconds. Because the requests complete quickly, concurrency may be low, yet the sending rate is very high. **limit_req** is well suited for controlling this scenario.
- A client sends only 3 requests, but each takes 30 seconds to complete. The sending rate is not high, yet the requests hold resources for a long time. **limit_conn** can limit the number of coexisting requests.

A system may need both. Rate limiting prevents clients from sending requests in overly aggressive bursts; concurrency limiting prevents too many long-running jobs from occupying resources simultaneously.

## 2. Request Rate Limiting with limit_req

### 2.1. Leaky Bucket and Average Rate

Nginx uses the **leaky bucket** algorithm to track request volume exceeding the configured rate. You can picture a bucket receiving requests at the input and letting requests pass through at a steady pace. If requests arrive in a burst, the excess is accumulated within the burst limit; once the allowed capacity is exceeded, Nginx rejects the request.

Declare the state zone with **limit_req_zone** in the **http** block:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=5r/s;
}
~~~

Meaning:

- **$binary_remote_addr** is the client identification key based on the IP address in binary form.
- **zone=api_rate:10m** creates a shared memory zone named `api_rate` with a size of 10 MB to store the state of the keys.
- **rate=5r/s** sets an average rate of 5 requests per second per key.

The state zone is shared across worker processes of the **same Nginx instance**. As a result, multiple workers still calculate limits against the same state. If the system has multiple independent Nginx instances, each instance has its own state zone; this policy does not automatically create a cluster-wide quota.

Apply the declared zone with **limit_req** in **server** or **location**:

~~~nginx
location /api/ {
    limit_req zone=api_rate;
    proxy_pass http://api_backend;
}
~~~

When **burst** is not specified, requests exceeding the allowed rate may be rejected immediately. To absorb short traffic spikes, you can use **burst**.

### 2.2. burst, nodelay, and delay

Example:

~~~nginx
location /api/ {
    limit_req zone=api_rate burst=10;
    proxy_pass http://api_backend;
}
~~~

With **burst=10**, Nginx allows up to 10 requests exceeding the average pace to be held in the burst portion. Without **nodelay**, requests exceeding the rate are delayed to smooth out the processing pace. Clients may have to wait before the request is forwarded to the next processing stage.

If you use:

~~~nginx
limit_req zone=api_rate burst=10 nodelay;
~~~

requests within the burst portion are processed immediately instead of waiting for the bucket's leak pace. The burst portion is still bounded; once the allowed threshold is exceeded, subsequent requests continue to be rejected. **nodelay** does not disable the rate limit and does not make the limit infinite.

In Nginx versions supporting the **delay** parameter, you can choose a threshold before delaying begins:

~~~nginx
limit_req zone=api_rate burst=10 delay=5;
~~~

In this example, excess above the average threshold that falls within the first 5 burst slots is processed without delay; excess beyond that threshold but still within the burst is delayed. This creates a buffer for a small burst of requests and slows down larger surges before rejecting them.

Choose the handling mode according to client characteristics:

- Use **burst** with delay if clients can wait and you need to smooth out request spikes.
- Use **burst** with **nodelay** if you need to accept a short burst quickly while still capping the total excess.
- Use a small burst or no burst for abuse-sensitive endpoints after testing the impact on legitimate clients.

There is no single burst value that fits every API. Base it on actual request patterns, backend latency, and client retry behavior.

### 2.3. Choosing the Limiting Key

The key determines which requests share a single quota. Common choices include:

- **By client IP:** **$binary_remote_addr** is suitable when you want to apply a basic limit per IP address.
- **By authenticated user:** use an identifier authenticated and normalized by the application or a trusted authentication layer.
- **By endpoint group:** declare separate zones for public APIs, login, search, or resource-intensive endpoints.

If many users access the Internet through the same NAT, corporate proxy, or mobile network, IP-based limiting may force them to share one quota. Conversely, if a client can change IPs easily, IP-only limiting does not guarantee one user has only one quota.

Do not use a client-supplied header by default—such as **X-User-ID** or **X-API-Key**—as a trusted key. Clients can set those values themselves. Only use an identity when it has been authenticated, verified, and normalized by a trusted layer. For systems requiring per-account or per-API-key quotas, design authentication and rate limiting as a unified flow.

If Nginx sits behind a load balancer or CDN, **$binary_remote_addr** may only be the intermediate proxy's address. Configure the Real IP module only with the address ranges of trusted proxies; do not trust arbitrary **X-Forwarded-For** values from the Internet. Illustrative example when an upstream proxy uses a verified network range:

~~~nginx
http {
    set_real_ip_from 192.0.2.0/24;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=5r/s;
}
~~~

The range **192.0.2.0/24** is a documentation-only range and must be replaced with the actual CIDR of your trusted proxy. If you have not yet verified the proxy chain and real client address, inspect the network flow before enabling IP-based limiting.

## 3. Concurrent Request Limiting with limit_conn

### 3.1. What Does Nginx Count?

Declare the state zone with **limit_conn_zone** in the **http** block:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=api_concurrent:10m;
}
~~~

Apply the limit in a location:

~~~nginx
location /api/ {
    limit_conn api_concurrent 20;
    proxy_pass http://api_backend;
}
~~~

This example limits each IP key in the **api_concurrent** zone to at most 20 concurrently processed requests.

It is essential to understand exactly what Nginx counts:

- A request is counted only after Nginx has finished reading the request headers and is actively processing that request.
- An idle keepalive connection waiting for the client to send the next request is not counted as an active request.
- An open TCP connection where the client has not yet sent the full request headers is not counted toward this limit.
- For HTTP/2 and HTTP/3, each concurrent request on a stream is counted as a separate connection for the purposes of the **limit_conn** module.

Therefore, **limit_conn** is a limit on the number of requests being processed per key, not a switch capping every open TCP socket. A client using a single HTTP/2 connection can open multiple concurrent streams, and those streams are counted individually.

### 3.2. When Is Concurrency Limiting Useful?

**limit_conn** is well suited for endpoints that take a long time to process or hold resources throughout the request:

- Uploading or downloading large files.
- Report-generation APIs, large data queries, or long-running tasks.
- Streaming endpoints or endpoints that keep responses open.
- Backends with a limited number of concurrent tasks or a small connection pool.

For example, if a user sends 50 simultaneous requests to a report-generation API where each request takes 20 seconds, concurrency limiting can keep the number of running requests within a threshold aligned with backend capacity.

However, **limit_conn** does not replace timeouts. A client can open a connection and send headers very slowly; because the request is not counted yet, you must combine appropriate timeouts such as **client_header_timeout** and **client_body_timeout**. **keepalive_timeout** manages the wait time for idle keepalive connections; **client_max_body_size** limits the body size. Each directive addresses a distinct aspect.

## 4. Combining Rate Limiting and Concurrency Limiting

An API often needs both mechanisms. Example below:

~~~nginx
http {
    limit_req_zone  $binary_remote_addr zone=api_rate:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=api_concurrent:10m;

    log_format rate_audit
        '$remote_addr "$request" status=$status '
        'limit_req=$limit_req_status '
        'limit_conn=$limit_conn_status '
        'request_time=$request_time';

    upstream api_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 443 ssl;
        server_name api.example.com;

        limit_req_status 429;
        limit_conn_status 429;

        location /api/ {
            limit_req zone=api_rate burst=10 nodelay;
            limit_conn api_concurrent 20;

            proxy_pass http://api_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

In this configuration:

- **limit_req_zone** sets an average rate of 5 requests/second per IP.
- **burst=10 nodelay** allows a short spike within the burst limit without delaying those requests.
- **limit_conn_zone** tracks the number of active requests under the same IP key.
- **limit_conn ... 20** caps concurrent requests at a maximum of 20 per IP.
- The two status directives set the rejection response to HTTP 429 Too Many Requests.
- The status variables are written to the access log to analyze passed, delayed, or rejected requests.

This is an illustrative configuration. You must tune rate, burst, concurrent request limits, TLS certificates, upstreams, and client identification based on real traffic. Do not copy these numbers straight into production without measuring and testing.

### 4.1. Why Use HTTP 429?

By default, Nginx returns HTTP 503 for requests limited by these two modules. You can change this with:

~~~nginx
limit_req_status 429;
limit_conn_status 429;
~~~

429 indicates that the client sent too many requests in a given period or exceeded the limiting policy. Clients should handle this response with a retry policy using backoff and jitter; retrying immediately in a tight loop can worsen overload.

Nginx does not automatically compute an exact **Retry-After** value for every limit policy. If you want to emit that header, clearly determine the wait duration based on the policy and client retry behavior; do not set a fixed number that misleads clients.

## 5. Observing and Testing Policies

### 5.1. Logging Limit Status to the Access Log

You can log the status of both modules:

~~~nginx
log_format rate_audit
    '$time_iso8601 '
    'client=$remote_addr '
    'request="$request" '
    'status=$status '
    'limit_req=$limit_req_status '
    'limit_conn=$limit_conn_status '
    'rt=$request_time';

access_log /var/log/nginx/rate_audit.log rate_audit;
~~~

Common values:

| Variable | Value | Meaning |
|---|---|---|
| **$limit_req_status** | **PASSED** | Request did not exceed the limit |
| **$limit_req_status** | **DELAYED** | Request was delayed due to rate limit |
| **$limit_req_status** | **REJECTED** | Request was rejected |
| **$limit_req_status** | **DELAYED_DRY_RUN** | Would have been delayed in dry-run mode |
| **$limit_req_status** | **REJECTED_DRY_RUN** | Would have been rejected in dry-run mode |
| **$limit_conn_status** | **PASSED** | Request did not exceed the concurrency limit |
| **$limit_conn_status** | **REJECTED** | Request was rejected due to concurrency limit |
| **$limit_conn_status** | **REJECTED_DRY_RUN** | Would have been rejected in dry-run mode |

These status variables are available in the Nginx versions that support them; check your installed version before adding them to the log format. Logs should also be protected with proper access permissions and retention periods because they may contain IPs, URLs, and operational data.

### 5.2. Testing in Dry-Run Mode

Before rejecting real requests, you can use dry-run mode if your Nginx version supports it (since 1.17.1):

~~~nginx
location /api/ {
    limit_req_dry_run on;
    limit_conn_dry_run on;

    limit_req zone=api_rate burst=10 nodelay;
    limit_conn api_concurrent 20;

    proxy_pass http://api_backend;
}
~~~

Dry-run records requests that would have been delayed or rejected without enforcing the corresponding limiting action. This lets operations teams observe the proportion of affected requests before enabling enforcement.

During the testing phase:

1. Collect access logs and **limit_req**/**limit_conn** statuses.
2. Identify client groups, endpoints, and time windows with many flagged requests.
3. Cross-reference against legitimate traffic, scheduled jobs, application retries, and backend load.
4. Adjust the key, rate, burst, and concurrency limit.
5. Once results match objectives, turn off dry-run and monitor 429 responses along with business error rates.

Dry-run does not prove every client is protected; it only helps observe policy impact on test traffic. Test with a representative workload before enforcing.

### 5.3. Measuring with Concurrent Load

You can use load generators such as **wrk** or **hey** on staging. Example:

~~~bash
wrk -t2 -c30 -d30s --latency https://api.example.com/api/test
~~~

This command generates load with 2 threads and 30 concurrent connections for 30 seconds. Observe latency, throughput, and access logs to determine which requests passed, were delayed, or were rejected. Keep the tool and parameters consistent when comparing policies.

To evaluate **limit_conn**, choose a test endpoint whose processing time is long enough for multiple requests to coexist. To evaluate **limit_req**, generate a burst of requests and inspect the number of delayed/rejected requests. A single benchmark may fail to isolate the two mechanisms if the endpoint responds too fast or the input load is uncontrolled.

Run heavy load tests only in authorized environments, ideally staging with backend and resource limits close to production. Never run arbitrary benchmarks against user-facing endpoints.

## 6. Choosing Policies by Endpoint Type

| Endpoint | Primary Risk | Policy to Consider |
|---|---|---|
| Login | Password guessing or repeated requests | Strict **limit_req** by IP and/or authenticated identity; combine with application-layer brute-force protection |
| OTP/email sending | Burst requests causing cost or user annoyance | **limit_req** by verified account/destination; business quota at the backend |
| Search | Rapid consecutive queries increasing DB load | **limit_req**; **limit_conn** if queries are long-running and many run concurrently |
| Report generation | Each request consumes CPU/DB for a long time | **limit_conn** to cap concurrent tasks; add application-level quotas or queues |
| Upload | Requests hold connections long and consume bandwidth/disk | **limit_conn**, timeouts, and **client_max_body_size**; may need separate rate limits |
| WebSocket or stream | Long-lived connections consuming resources | Evaluate concurrency limits and connection-lifecycle timeouts; carefully verify how clients are counted |
| Static assets | Many short requests, usually cached | Apply rate limits only when needed; prioritize cache/CDN and appropriate policies |

Do not use a single policy for every endpoint. Login, OTP sending, and report generation have different costs and impacts. You can create separate zones per group, each with its own rate and burst.

## 7. Misconceptions and Limitations to Know

### 7.1. limit_conn Does Not Count Every Open Socket

An idle TCP keepalive connection is not equivalent to a request being processed. Clients that open a socket without finishing the headers are not counted yet either. If the goal is to cap total file descriptors or sockets on the machine, check OS limits and worker configuration; **limit_conn** does not replace them.

### 7.2. IP-Based Rate Limiting Can Be Unfair

Many users may share a single public IP via NAT. Conversely, bots may distribute requests across many IPs. Therefore, IP-based limiting is useful as a baseline layer but is not a perfect user identifier. For account quotas, you need an authenticated identity and a trustworthy place to manage quotas.

### 7.3. State Zones Do Not Automatically Sync Across Multiple Nginx Instances

A shared memory zone is shared among worker processes of the same instance. If 4 independent instances each apply 5 requests/second per IP, a client may receive a higher effective allowance when requests are distributed across multiple instances. If you need cluster-wide or consistent account quotas, use an API gateway or centralized rate-limiting service with shared state.

### 7.4. Rate Limiting Does Not Replace DDoS Protection

Rate limiting at Nginx helps control HTTP traffic that has already reached this processing layer. It cannot absorb all distributed network-layer attacks or traffic exceeding link capacity. Internet-facing systems may require CDNs, WAFs, DDoS mitigation services, firewalls, and multi-layer limits.

### 7.5. Distinguishing from Other Limiting Directives

| Directive | Controls | How It Differs from These Two Modules |
|---|---|---|
| **limit_rate** | Response transmission rate to a client | Limits data transfer bandwidth, not requests/second |
| **client_max_body_size** | Maximum size of request body | Limits upload size, not rate or concurrency |
| **client_header_timeout** | Timeout for reading request headers | Reduces the risk of clients sending headers too slowly |
| **client_body_timeout** | Timeout between body reads | Controls wait interval when the client sends a body |
| **keepalive_timeout** | Duration an idle keepalive connection is kept open | Manages idle connection wait time |
| **worker_connections** | Maximum concurrent connections a worker can open | Worker-level connection capacity limit, not a per-client quota |

A single request can be rejected by multiple policy layers. Use logs and status codes to pinpoint which layer is acting; avoid raising all limits at once before finding the bottleneck.

## 8. Hands-On Exercise: Protecting an API with Both Limit Types

**Scenario:** An API has a `/api/search` endpoint receiving many short requests and a `/api/report` endpoint generating reports that take several seconds. The backend has limited processing capacity. The goal is to control search request rate and concurrent running reports per client IP.

**Execution:**

1. Confirm Nginx receives the correct client address. If there is a CDN/load balancer in front, verify the Real IP configuration and trust only verified proxies.
2. Declare the rate zone for search and the concurrency zone for reports in the **http** block.
3. Set the initial search rate based on legitimate traffic; choose a burst sufficient for normal UI behavior.
4. Set the concurrent request limit for reports according to backend CPU, DB, and worker capacity.
5. Enable **limit_req_dry_run** and **limit_conn_dry_run** in a test environment; log **$limit_req_status** and **$limit_conn_status**.
6. Generate representative load for both short requests and long-running requests. Inspect latency, throughput, flagged request counts, CPU, memory, and backend load.
7. Tune the key, rate, burst, and concurrency. Verify users behind NAT are not overly restricted and clients retry with backoff.
8. Switch to enforce with status 429, monitor logs, and watch user feedback. Have a rollback plan if legitimate requests are unexpectedly rejected.

Illustrative configuration example:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=search_rate:10m rate=8r/s;
    limit_conn_zone $binary_remote_addr zone=report_concurrent:10m;

    server {
        listen 443 ssl;
        server_name api.example.com;

        limit_req_status 429;
        limit_conn_status 429;

        location /api/search {
            limit_req zone=search_rate burst=12 delay=4;
            proxy_pass http://api_backend;
        }

        location /api/report {
            limit_conn report_concurrent 3;
            proxy_pass http://api_backend;
        }
    }
}
~~~

In this example, the search endpoint is throttled at an average rate of 8 requests/second with a burst of 12; the report endpoint allows at most 3 concurrently processed requests per IP. These numbers only illustrate how to separate policies. Measure real load to select appropriate values and consider per-account quotas if IP does not accurately represent users.

**Completion Criteria:**

- Explain that request rate and concurrency are two different quantities.
- Zones are declared in **http**, and policies are applied in the proper locations.
- Client addresses are determined from a trusted source.
- Logs distinguish passed, delayed, and rejected requests.
- Policies do not disrupt legitimate workloads in the tested scenarios.
- Monitoring, tuning, and rollback plans are in place.

## 9. Self-Check Questions

1. Why might a client exceed the rate limit without exceeding the concurrency limit?
2. A client sends 3 requests, each taking 30 seconds to process. Which mechanism limits the number of coexisting requests?
3. How does **burst=10 nodelay** differ from **burst=10**?
4. Why can **limit_conn** not replace **client_header_timeout**?
5. What happens if Nginx sits behind a CDN yet rate limiting still uses the CDN's IP address?
6. Why does a shared memory zone not guarantee a cluster-wide quota when there are multiple Nginx instances?
7. When should you use per-account quotas instead of IP-only limits?

When designing policies, start from each endpoint's behavior and backend capacity. Use **limit_req** to regulate requests over time, use **limit_conn** to cap active requests, then observe via logs and test before enforcing. Choosing a reliable identification key and setting thresholds based on legitimate traffic will protect the backend while keeping the user experience stable.
