# Measuring Load Before and After Tuning Connections, Buffering, or Compression

## 1. Lab Objectives

This lab helps you measure Nginx performance before and after modifying key parameters that commonly affect request handling and response delivery:

- **Connections:** worker count, `worker_connections`, client-to-Nginx keepalive, and Nginx-to-upstream connection reuse.
- **Buffering:** `proxy_buffering`, `proxy_buffer_size`, `proxy_buffers`, and `proxy_busy_buffers_size`.
- **Compression:** gzip for text-based responses such as JSON, HTML, CSS, and JavaScript.

You will deploy an Nginx reverse proxy in front of a Node.js API in Docker Compose. The `wrk` tool generates load from the host or a separate load generator machine. You will benchmark the same endpoint, concurrency, and duration under a baseline configuration, then adjust each parameter group sequentially and re-measure.

**Expected Outcomes:**

1. Build a repeatable Nginx and API environment.
2. Understand `worker_connections`, file descriptors, and upstream keepalive.
3. Observe the effect of proxy buffering on large responses and slow clients.
4. Measure the byte-reduction ratio of gzip alongside its CPU cost.
5. Collect requests/second, p50/p95/p99 latencies, connection errors, CPU, and memory.
6. Compare results fairly, recognizing when a new configuration helps versus when it merely shifts the bottleneck to another resource.

This lesson belongs to the **Hands-on Lab** chapter of the **NETWORK_PROXY_NGINX** module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting.

## 2. Benchmarking Principles

### 2.1. Measure Baseline Before Optimizing

A baseline represents the initial configuration's behavior in a fixed environment. It serves as a comparison reference, not a universal performance number across all hardware.

Record at least:
- Host CPU model, core count, and memory.
- Versions of Docker, Nginx, Node.js, and `wrk`.
- Active Nginx configuration.
- Endpoint, response size, and HTTP version.
- Thread count, connection count, and duration per run.
- Requests/second, latency, and socket errors from `wrk`.
- CPU/memory usage of the Nginx and API containers.

Run a warm-up before recording metrics. Execute at least three runs per configuration under identical conditions and compare the median. Never run benchmarks alongside builds, backups, or competing workloads on the same machine.

### 2.2. Measure One Change at a Time

Do not change all parameters simultaneously and guess which parameter caused the gain. Follow this experimental sequence:

1. Baseline: initial configuration without upstream keepalive, enlarged buffers, or gzip.
2. Phase A — Connections: adjust only worker capacity and upstream keepalive.
3. Phase B — Buffering: keep the measured connection config, and adjust only buffer policies.
4. Phase C — Gzip/combined: keep connections and buffering, add gzip, and measure the combined configuration.

In each phase, modify only the group under test. If multiple parameters within a group change together, document them as a single change set.

### 2.3. Key Metrics to Understand

| Metric | Meaning | How to Interpret |
|---|---|---|
| Requests/sec | Completed requests per second | Higher is generally better provided responses stay valid |
| Average latency | Mean response time | Can mask slow tail requests |
| p50 / p95 / p99 | Latency percentiles | Rising p95/p99 can signal queueing or saturation |
| Socket errors | Connect, read, write, or timeout errors at the load generator | Must be checked before trusting requests/sec |
| CPU | CPU utilization of Nginx and backend | Gzip can increase CPU while reducing transmitted bytes |
| Memory | Container/process memory | Large buffers and high connection counts increase memory |
| Bytes transferred | Data volume transferred | Evaluates gzip efficiency and response sizes |

Never choose a configuration solely for higher requests/sec. A setup that spikes p99, introduces errors, or exceeds CPU/memory budgets is not a sound optimization.

### 2.4. Benchmark Limitations

`wrk` is a load generator, not a perfect distributed-system profiler. The machine running `wrk` can itself hit CPU, socket, or network bottlenecks. Local single-machine benchmarks also do not fully represent production TLS, WAN, CDN, multi-worker Nginx, or multi-backend topologies.

If the load generator hits 100% CPU or reports numerous client-side socket errors, reduce concurrency or run the load generator on a dedicated machine before concluding Nginx reached its limit.

## 3. Preparing the Environment

### 3.1. Prerequisites

Required:
- Docker Engine or Docker Desktop and Docker Compose plugin.
- `wrk` on the host or a separate Linux host acting as the load generator.
- Terminal with `curl`.
- At least two CPU cores and enough memory to run two containers plus the load generator.

Verify:

~~~bash
docker version
docker compose version
curl --version
wrk --version
~~~

On Windows, run `wrk` inside WSL2 or on a Linux host on the same network. Never run `wrk` inside the Nginx container, as it will compete with the proxy for CPU and skew measurements.

`bash` commands in this lesson target Linux/macOS/WSL2. In Windows PowerShell, use `curl.exe` instead of `curl` to invoke the curl binary rather than the `Invoke-WebRequest` alias.

Example installation on Ubuntu/WSL2:

~~~bash
sudo apt-get update
sudo apt-get install -y wrk
~~~

On macOS:

~~~bash
brew install wrk
~~~

### 3.2. Directory Structure

Create working directory `nginx-performance-lab`:

~~~text
nginx-performance-lab/
├── compose.yaml
├── api/
│   └── server.js
└── nginx/
    ├── baseline.conf
    ├── connection.conf
    ├── buffered.conf
    ├── tuned.conf
    └── nginx.conf
~~~

- `compose.yaml` defines the two services.
- `api/server.js` provides health, payload, and connection-diagnostic endpoints.
- `nginx/baseline.conf` is the baseline configuration.
- `nginx/connection.conf` tunes only connections.
- `nginx/buffered.conf` adds buffering.
- `nginx/tuned.conf` is the final combined configuration with keepalive, buffering, and gzip.
- `nginx/nginx.conf` is the file mounted into the container.

Create the `api` and `nginx` directories before saving files.

## 4. Creating the Backend API for Benchmarking

### 4.1. File api/server.js

The backend uses Node.js's built-in HTTP module with no external packages. Endpoints are designed to test small responses, large responses, and upstream connection reuse.

~~~javascript
const http = require('node:http');
const { URL } = require('node:url');

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://api.internal');

  res.setHeader('Cache-Control', 'no-store');

  if (req.method === 'GET' && url.pathname === '/health') {
    const body = JSON.stringify({ status: 'ok' });
    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Content-Length': Buffer.byteLength(body)
    });
    res.end(body);
    return;
  }

  if (req.method === 'GET' && url.pathname === '/payload') {
    const requested = Number.parseInt(url.searchParams.get('bytes') || '262144', 10);
    const size = Number.isFinite(requested)
      ? Math.min(Math.max(requested, 1024), 1048576)
      : 262144;
    const body = JSON.stringify({ size, data: 'x'.repeat(size) });

    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Content-Length': Buffer.byteLength(body)
    });
    res.end(body);
    return;
  }

  if (req.method === 'GET' && url.pathname === '/diag') {
    const body = JSON.stringify({
      remotePort: req.socket.remotePort,
      httpVersion: req.httpVersion,
      connection: req.headers.connection || ''
    });

    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Content-Length': Buffer.byteLength(body)
    });
    res.end(body);
    return;
  }

  const body = JSON.stringify({ error: 'not found' });
  res.writeHead(404, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(body)
  });
  res.end(body);
});

server.keepAliveTimeout = 65000;
server.headersTimeout = 66000;

server.listen(3000, '0.0.0.0', () => {
  console.log('Benchmark API listening on port 3000');
});
~~~

### 4.2. Endpoint Meanings

| Endpoint | Response | Purpose |
|---|---|---|
| `GET /health` | Small JSON | Measures base connection and request overhead |
| `GET /payload?bytes=262144` | JSON with ~256 KiB repeated data | Measures buffering, data transfer, and gzip |
| `GET /diag` | JSON with backend socket remote port | Observes whether Nginx reuses upstream connections |
| Other endpoints | JSON 404 | Checks nonexistent route handling |

The `/payload` endpoint caps data at roughly 1 MiB so benchmarks do not accidentally allocate excessive payloads. Repeated characters make gzip byte reduction clear; they do not represent all production JSON payloads.

`Content-Length` is set explicitly so Nginx knows response length and applies `gzip_min_length` consistently. The backend holds upstream keepalive for 65 seconds to exceed the idle connection cache duration in the tuned configuration.

### 4.3. File compose.yaml

~~~yaml
services:
  api:
    image: node:22-alpine
    working_dir: /app
    command: ["node", "server.js"]
    volumes:
      - ./api/server.js:/app/server.js:ro
    expose:
      - "3000"
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 2s
      retries: 10

  nginx:
    image: nginx:1.28-alpine
    ports:
      - "8080:80"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      api:
        condition: service_healthy
    ulimits:
      nofile:
        soft: 8192
        hard: 8192
~~~

Only Nginx publishes port 8080 to the host. The API exposes port 3000 solely inside the Docker network, so the load generator calls Nginx at `http://localhost:8080` rather than hitting the backend directly.

`depends_on` with `service_healthy` lets Compose wait for health checks at startup. It is not a continuous health monitor nor does it update upstream entries if the API container changes IP.

## 5. Baseline Configuration

### 5.1. File nginx/baseline.conf

The baseline keeps settings minimal to establish a reference point:
- A single worker process to easily observe limits in the lab.
- `worker_connections 128` per worker.
- No upstream keepalive; proxy uses HTTP/1.0 and closes upstream connections after each request.
- Default Nginx buffer sizes.
- Gzip disabled.

~~~nginx
worker_processes 1;
worker_rlimit_nofile 8192;

events {
    worker_connections 128;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    sendfile on;
    keepalive_timeout 5s;

    upstream api_backend {
        server api:3000;
    }

    server {
        listen 80 default_server;
        server_name _;

        location / {
            proxy_http_version 1.0;
            proxy_set_header Connection close;
            proxy_set_header Host $host;
            proxy_pass http://api_backend;
        }
    }
}
~~~

`worker_connections` limits concurrent connections per worker. Each proxied request typically uses at least two concurrent connections: client-to-Nginx and Nginx-to-upstream. Therefore `worker_connections 128` does not mean 128 concurrent proxied requests. Actual request capacity also depends on idle connections, other sockets, worker count, and file descriptor limits.

`worker_rlimit_nofile` and Compose `ulimits.nofile` set file descriptor limits high enough so OS limits do not prematurely constrain the baseline before hitting `worker_connections`.

### 5.2. Save Baseline Configuration and Start

On Linux/macOS:

~~~bash
cp nginx/baseline.conf nginx/nginx.conf
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

On Windows PowerShell:

~~~powershell
Copy-Item .\nginx\baseline.conf .\nginx\nginx.conf
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

If the API is not healthy or Nginx fails to start, read logs:

~~~bash
docker compose logs --tail=100 api
docker compose logs --tail=100 nginx
~~~

### 5.3. Verify Functionality Before Benchmarking

~~~bash
curl -i http://localhost:8080/health
curl -i http://localhost:8080/payload?bytes=262144
curl -i http://localhost:8080/diag
~~~

Expect all three endpoints to return 200. `/payload` returns a large JSON body; `/diag` shows the port observed by the backend. Start benchmarking only once health checks and responses are stable.

## 6. Measuring the Baseline

### 6.1. Run Warm-Up

Warm-up reduces container startup, JIT compilation, and initial cache effects:

~~~bash
wrk -t2 -c20 -d15s --latency http://localhost:8080/health
~~~

Do not record warm-up numbers in the comparison table.

### 6.2. Benchmark Small Endpoint for Connection Behavior

~~~bash
wrk -t4 -c100 -d45s --latency http://localhost:8080/health
~~~

Record:
- Requests/sec.
- Latency average, stdev, max, and percentiles.
- Socket errors (connect, read, write, timeout).
- CPU and memory of Nginx/API during the run.

With a single worker and 128 worker connections in the baseline, 100 concurrent clients can push Nginx against its limit since each proxied request needs both a client socket and an upstream socket. If connection errors occur, record them; you can then re-run with `-c40` for an unsaturated baseline reference.

### 6.3. Benchmark Large Response Endpoint

~~~bash
wrk -t4 -c40 -d45s --latency 'http://localhost:8080/payload?bytes=262144'
~~~

Large responses reveal throughput and data transfer costs. The baseline has no compression, so bytes transferred stay close to the raw JSON size plus HTTP overhead.

Never compare baseline `/health` against tuned `/payload`. Endpoint, response size, and concurrency must match.

### 6.4. Record Results

Use this table to store metrics for each run:

| Config | Endpoint | Threads | Connections | Duration | Requests/sec | p50 | p95 | p99 | Socket errors | CPU Nginx/API | Memory |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| Baseline | `/health` | 4 | 100 | 45s |  |  |  |  |  |  |  |
| Baseline | `/payload?bytes=262144` | 4 | 40 | 45s |  |  |  |  |  |  |  |

Run at least three iterations per endpoint. Use the median of the three runs, while preserving any run with socket errors for investigation rather than discarding it.

## 7. Tuning Connections and Worker Capacity

### 7.1. File nginx/connection.conf — Connection Phase

Start by modifying only worker and upstream connection settings. In Phase A, do not add expanded buffers or gzip yet:

~~~nginx
worker_processes auto;
worker_rlimit_nofile 8192;

events {
    worker_connections 4096;
    multi_accept on;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    sendfile on;
    tcp_nopush on;
    keepalive_timeout 30s;
    keepalive_requests 1000;

    upstream api_backend {
        server api:3000;
        keepalive 64;
        keepalive_timeout 50s;
        keepalive_requests 1000;
    }

    server {
        listen 80 default_server;
        server_name _;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_pass http://api_backend;
        }
    }
}
~~~

Save this code block as `nginx/connection.conf` for Phase A.

Key changes:
- `worker_processes auto` spawns workers matching available CPUs visible to Nginx.
- `worker_connections 4096` increases maximum connections per worker; file descriptor limits must remain large enough.
- `keepalive_timeout 30s` holds idle client-to-Nginx connections longer.
- `keepalive 64` in upstream caches up to 64 idle upstream connections per worker.
- `proxy_http_version 1.1` and `proxy_set_header Connection ""` enable persistent upstream connections.
- `keepalive_requests` caps requests served over one keepalive connection before Nginx closes it and opens a new one.

Note: `keepalive 64` is the number of cached idle upstream connections per worker, not a cap on total active connections to the backend. With multiple workers, total cached idle connections can exceed 64.

### 7.2. Distinguish the Two Types of Keepalive

| Setting | Connection Kept Alive |
|---|---|
| `keepalive_timeout` in `http`/`server` | Client-to-Nginx connection after response finishes |
| `keepalive` in `upstream` | Number of idle upstream connections cached per worker |
| `keepalive_timeout` in `upstream` | How long an idle upstream connection stays in cache |
| Node `server.keepAliveTimeout` | How long the backend keeps an idle HTTP socket open |

The tuned config sets Nginx's upstream idle timeout to 50 seconds, shorter than Node's 65-second keepalive timeout. This reduces the risk of Nginx holding a socket longer than the backend and encountering a socket already closed by the backend.

### 7.3. Verify Upstream Connection Reuse

After enabling Phase A, send several sequential requests:

~~~bash
for i in 1 2 3 4 5; do
  curl -sS http://localhost:8080/diag
  printf '\n'
done
~~~

On PowerShell:

~~~powershell
1..5 | ForEach-Object { curl.exe -sS http://localhost:8080/diag }
~~~

When upstream keepalive works, sequential requests handled by the same worker often show the same `remotePort` at the backend. The value may change if the connection expires, another worker handles the request, or the backend closes the socket. Treat this as an illustration, not a throughput conclusion from a sequential curl loop.

### 7.4. Re-Measure the Connection Phase Alone

Save config A, validate, and reload:

~~~bash
cp nginx/connection.conf nginx/nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

On PowerShell:

~~~powershell
Copy-Item .\nginx\connection.conf .\nginx\nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

At this point `connection.conf` holds only Phase A connection settings. Re-run the exact `wrk` commands and concurrency used for the baseline. Record Phase A results separately before adding buffering or gzip.

Increasing `worker_connections` alone does not speed up the backend. It only increases connection capacity; if CPU, backend, network, or file descriptors are the bottleneck, throughput may not improve while memory/socket usage may rise.

## 8. Tuning Proxy Buffering

### 8.1. Why Does Buffering Affect Performance?

With `proxy_buffering on`, Nginx reads the upstream response into its own buffers and then sends data to the client. If a client reads slowly, Nginx can still release the upstream once the response is received, using memory buffers or spilling excess data to temporary files. This reduces how long backends must hold connections open simply for a slow client.

With `proxy_buffering off`, Nginx streams response data to the client more synchronously with the upstream delivery pace. Slow clients can keep upstream connections tied up longer. In return, Nginx avoids buffering the response in that manner.

Key directives:

| Directive | Role |
|---|---|
| `proxy_buffering` | Enables/disables buffering responses from upstream |
| `proxy_buffer_size` | Size of the initial buffer, typically used to read response headers |
| `proxy_buffers` | Count and size of buffers for the rest of the response |
| `proxy_busy_buffers_size` | Limits buffers actively busy sending to the client while others continue reading |

### 8.2. Phase B Configuration

Create `buffered.conf` from `connection.conf`, then add buffering directives inside the proxy location. You can use the full configuration below:

~~~nginx
worker_processes auto;
worker_rlimit_nofile 8192;

events {
    worker_connections 4096;
    multi_accept on;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    sendfile on;
    tcp_nopush on;
    keepalive_timeout 30s;
    keepalive_requests 1000;

    upstream api_backend {
        server api:3000;
        keepalive 64;
        keepalive_timeout 50s;
        keepalive_requests 1000;
    }

    server {
        listen 80 default_server;
        server_name _;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 16 16k;
            proxy_busy_buffers_size 64k;

            proxy_pass http://api_backend;
        }
    }
}
~~~

With this configuration, the declared response buffer budget for a single request can reach roughly 272 KiB (initial 16 KiB buffer plus 16 × 16 KiB buffers), excluding overhead. This is the maximum configured budget across those buffers; Nginx allocates dynamically as needed. With many concurrent large responses, memory usage can grow substantially. Data exceeding memory buffers can be written to proxy temporary files when buffering is enabled.

Save the complete config above as `nginx/buffered.conf`. Load Phase B config:

~~~bash
cp nginx/buffered.conf nginx/nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

On PowerShell:

~~~powershell
Copy-Item .\nginx\buffered.conf .\nginx\nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Re-run `/payload?bytes=262144` and the slow-client test. Record Phase B separately against A; do not enable gzip during this phase.

`proxy_buffer_size` also governs response header reading. If an upstream sends headers exceeding the initial buffer, Nginx may log `upstream sent too big header`. Raise the value only when logs prove oversized headers are the cause; never enlarge buffers globally by guesswork.

### 8.3. Test Buffering With a Slow Client

Use a 1 MiB response and throttle client download speed:

~~~bash
curl --limit-rate 64k -o /dev/null \
  -w 'total_seconds=%{time_total} downloaded_bytes=%{size_download}\n' \
  'http://localhost:8080/payload?bytes=1048576'
~~~

Observe `docker stats` and Nginx access logs while the request runs. With buffering on, Nginx can finish reading from the upstream quickly and then drip data to the slow client from buffers or temporary files. With buffering off, client download pace can keep the upstream response connection open longer.

For comparison, toggle only `proxy_buffering on` to `off` in a separate test pass while keeping buffer sizes, endpoint, and client rate identical. Then switch back to `on` and retest. Never alter keepalive or gzip simultaneously during this check.

### 8.4. When Should Buffers Be Increased?

Increasing buffers can help when:
- Upstream responses are large and logs show heavy temporary-file writes.
- Response headers are legitimately large.
- Backends hold connections open too long due to slow clients while buffering was off.

Increasing buffers can hurt when:
- Many large responses run concurrently.
- The Nginx container has a low memory limit.
- Responses are already small and buffering is not a bottleneck.
- Huge buffers merely mask backends generating overly bloated responses.

For large downloads or streaming, buffer choices depend on latency, memory, disk I/O, and backend capacity requirements. No single buffer profile fits every endpoint.

## 9. Tuning Gzip and Measuring Data Volume

### 9.1. Gzip Configuration

Gzip reduces transmitted bytes for compressible content at the cost of Nginx CPU to compress responses. Add these directives to the `http` context:

~~~nginx
gzip on;
gzip_min_length 1024;
gzip_comp_level 4;
gzip_vary on;
gzip_proxied any;
gzip_types
    application/json
    application/javascript
    application/xml
    text/plain
    text/css;
~~~

Meaning:
- `gzip on` enables the gzip filter.
- `gzip_min_length 1024` compresses only responses meeting the length threshold when Nginx knows Content-Length.
- `gzip_comp_level 4` picks a moderate compression level balancing CPU and size.
- `gzip_vary on` adds `Vary: Accept-Encoding` so caches distinguish compressed from uncompressed responses.
- `gzip_proxied any` allows compressing proxied responses per directive policy.
- `gzip_types` lists MIME types to compress; `text/html` is already handled by default in Nginx.

Do not compress every data type. JPEG/PNG images, videos, and already-compressed archives shrink negligibly while burning CPU. Over TLS, avoid compressing secret content partially controllable by an attacker if compression side-channels apply; evaluate against your threat model.

### 9.2. Measure Uncompressed vs. Gzipped Responses

Perform this check after loading `tuned.conf` in Section 10.2. Prior to that, Phase B config has gzip disabled, so responses remain uncompressed.

Measure downloaded bytes without sending `Accept-Encoding`:

~~~bash
curl -sS -o /dev/null \
  -w 'plain_bytes=%{size_download}\n' \
  'http://localhost:8080/payload?bytes=262144'
~~~

Then request gzip:

~~~bash
curl -H 'Accept-Encoding: gzip' -sS -D - -o /dev/null \
  -w 'gzip_bytes=%{size_download}\n' \
  'http://localhost:8080/payload?bytes=262144'
~~~

The second command omits `--compressed` because we want to measure compressed bytes transferred on the wire without curl decompressing them. Verify response headers include `Content-Encoding: gzip` and `Vary: Accept-Encoding`.

Calculate byte reduction ratio:

~~~text
compression_reduction_percent =
  (1 - gzip_bytes / plain_bytes) * 100
~~~

Repeated data in the lab compresses exceptionally well, so the byte reduction will be much higher than real JSON with random or pre-compressed data. Never use this synthetic payload's ratio as a direct production forecast.

### 9.3. Measure CPU Load With Gzip Enabled

Before enabling gzip, while `buffered.conf` is running, run a measurement sending `Accept-Encoding: gzip`. The server still returns uncompressed responses in Phase B; this run sets a baseline with the exact same request header:

~~~bash
wrk -t4 -c40 -d45s --latency \
  -H 'Accept-Encoding: gzip' \
  'http://localhost:8080/payload?bytes=262144'
~~~

Next, switch to the tuned configuration in Section 10 and re-run the exact same command. Run `wrk` against `/payload` with the same threads/connections/duration and `Accept-Encoding: gzip` header:

~~~bash
wrk -t4 -c40 -d45s --latency \
  -H 'Accept-Encoding: gzip' \
  'http://localhost:8080/payload?bytes=262144'
~~~

Compare the two runs carrying the identical `Accept-Encoding: gzip` header between Phase B and Phase C. Use the curl measurements from Section 9.2 to compare bytes between uncompressed and compressed responses:
- Requests/sec.
- p95/p99 latency.
- Nginx CPU.
- API CPU.
- Bytes transferred.
- Socket errors.

Gzip can improve network throughput while increasing Nginx CPU. If Nginx CPU saturates, requests/sec may drop despite transferring fewer bytes. If network bandwidth is the bottleneck, gzip can improve both latency and throughput.

Phase C uses the combined config in Section 10.1, which keeps B's keepalive and buffers and adds gzip. Therefore compare C against B for the incremental effect of gzip, and compare C against baseline for the cumulative effect of all changes.

### 9.4. Cache and Gzip Considerations

- Caches must store separate variants by `Accept-Encoding`; `Vary: Accept-Encoding` helps HTTP caches distinguish variants.
- Avoid re-compressing responses already compressed by upstreams if unnecessary.
- Do not enable gzip by default for binary media or all MIME types.
- Test clients that do not support gzip; Nginx must send uncompressed responses when clients do not advertise `Accept-Encoding: gzip`.
- Measure CPU and bytes together to see the trade-off instead of looking solely at compression ratios.

## 10. Combined Tuned Configuration

### 10.1. File nginx/tuned.conf

After benchmarking connections, buffering, and gzip separately, use the combined config below to verify all changes working together:

~~~nginx
worker_processes auto;
worker_rlimit_nofile 8192;

events {
    worker_connections 4096;
    multi_accept on;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    sendfile on;
    tcp_nopush on;
    keepalive_timeout 30s;
    keepalive_requests 1000;

    upstream api_backend {
        server api:3000;
        keepalive 64;
        keepalive_timeout 50s;
        keepalive_requests 1000;
    }

    gzip on;
    gzip_min_length 1024;
    gzip_comp_level 4;
    gzip_vary on;
    gzip_proxied any;
    gzip_types
        application/json
        application/javascript
        application/xml
        text/plain
        text/css;

    server {
        listen 80 default_server;
        server_name _;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 16 16k;
            proxy_busy_buffers_size 64k;

            proxy_pass http://api_backend;
        }
    }
}
~~~

### 10.2. Switch to the Combined Configuration

On Linux/macOS:

~~~bash
cp nginx/tuned.conf nginx/nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

On PowerShell:

~~~powershell
Copy-Item .\nginx\tuned.conf .\nginx\nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Reload only when `nginx -t` succeeds. If reload fails, inspect the error log and restore the latest tested configuration file.

### 10.3. Measure Combined Config and Compare

Re-run the exact baseline benchmarks:
- `/health` with the same threads, connections, and duration.
- `/payload?bytes=262144` with the same threads, connections, and duration.
- Gzip and non-gzip curl calls to record byte counts.
- Slow-client curl call to verify buffering.

The combined config may not equal the exact sum of individual improvements because CPU, network, and backend interact. Record combined metrics as an independent measurement rather than adding percentage gains across phases.

## 11. Reading Results and Evaluating the Configuration

### 11.1. Measure Resources During Benchmarks

Open a separate terminal and run:

~~~bash
docker compose stats
~~~

Record CPU and memory for both Nginx and the API while `wrk` runs. You can also run:

~~~bash
docker stats --no-stream
~~~

Read logs after each run:

~~~bash
docker compose logs --tail=100 nginx
docker compose logs --tail=100 api
~~~

Verify running config:

~~~bash
docker compose exec nginx nginx -T
~~~

`nginx -T` output may contain hostnames, paths, and internal details; do not paste it verbatim into public tickets.

### 11.2. Summary Table Across Phases

Record median metrics from at least three runs per endpoint:

| Phase | New Change | Health RPS | Health p95/p99 | Payload RPS | Payload p95/p99 | Payload bytes | Nginx CPU | API CPU | Errors |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Baseline | Unoptimized |  |  |  |  |  |  |  |  |
| A — Connection | Worker capacity + upstream keepalive |  |  |  |  |  |  |  |  |
| B — Buffer | Response proxy buffer sizes |  |  |  |  |  |  |  |  |
| C — Gzip/combined | A + B, plus text response compression |  |  |  |  |  |  |  |  |

To compare gzip performance, keep endpoint, payload, threads, connections, duration, and `Accept-Encoding: gzip` identical between Phase B and Phase C. Record `size_download` from Section 9.2's curl or bytes transferred from the load generator to evaluate byte reduction.

### 11.3. Calculating Deltas

For throughput:

~~~text
throughput_change_percent =
  (new_rps - baseline_rps) / baseline_rps * 100
~~~

For latency, negative values indicate lower latency:

~~~text
latency_change_percent =
  (new_latency - baseline_latency) / baseline_latency * 100
~~~

For byte reduction via gzip:

~~~text
bytes_reduction_percent =
  (plain_bytes - gzip_bytes) / plain_bytes * 100
~~~

Do not collapse throughput and latency into a single composite score without defined SLOs/weightings. A config that raises throughput while pushing p99 past SLO may be unacceptable.

### 11.4. Interpreting Result Patterns

| Observation | Likelihood | Next Step |
|---|---|---|
| A increases RPS, cuts connect overhead, CPU nearly flat | Upstream keepalive eliminated connection-setup cost | Keep config and test higher load |
| A shows no gain | Backend or load generator is the bottleneck; workload wasn't connection-churn bound | Check CPU, upstream latency, and socket metrics |
| B reduces how long backend holds connections on slow clients | Buffering decouples upstream speed from client speed | Monitor memory and temporary-file I/O |
| B spikes memory sharply | Large buffers multiplied by many concurrent responses | Reduce buffer count/size or scope to needed routes |
| C drops bytes sharply yet raises Nginx CPU | Gzip trades CPU for network bandwidth | Pick a lower compression level or compress only suitable MIME/responses |
| C increases p99 latency and saturates CPU | Compression became the CPU bottleneck | Lower compression level, narrow gzip scope, or add CPU |
| Combined performs worse than individual phases | Changes interact or a resource saturated | Disable groups one at a time to find a stable combination |
| Socket errors increase | Hit connection, file descriptor, or load-generator limits | Check error logs, ulimit, and load-generator CPU |

### 11.5. Estimating Connection Capacity

A worker's theoretical concurrent connection limit is `worker_connections`. In a reverse proxy, an active proxied request typically holds one client connection and one upstream connection. Thus a rough estimate of concurrent proxied requests is close to:

~~~text
proxied_requests_per_worker ≈ worker_connections / 2
~~~

Total theoretical capacity must account for worker count, idle connections, management sockets, file descriptors, and OS limits. This is solely an estimate to explain why request concurrency is lower than connection count; never treat it as production capacity without real load testing.

`keepalive` in upstream reduces TCP connection churn, yet idle connections still occupy sockets and file descriptors. Raising workers/connections does not replace checking `nofile` limits, memory, backend connection pools, and load balancer caps.

## 12. Common Benchmarking and Tuning Pitfalls

| Symptom | Possible Cause | How to Resolve |
|---|---|---|
| `worker_connections are not enough` | Concurrent connections exceed per-worker limit | Carefully raise `worker_connections`; verify `worker_rlimit_nofile` and Compose `ulimits.nofile` |
| Nginx returns 502 after enabling upstream keepalive | Backend closes idle sockets sooner than Nginx or handles persistent connections poorly | Compare upstream idle timeouts, keep Node timeout longer than Nginx upstream timeout, inspect error log |
| `upstream sent too big header` | Upstream response headers exceed `proxy_buffer_size` | Inspect actual headers, then enlarge initial buffer in the specific location if needed |
| Missing `Content-Encoding: gzip` | Client omitted `Accept-Encoding`, MIME type missing from `gzip_types`, response smaller than `gzip_min_length`, or gzip disabled | Check request headers, Content-Type, Content-Length, and effective config |
| Gzip barely shrinks bytes | Payload is incompressible or already compressed | Measure with production-like data; do not force compression on already-compressed media |
| High Nginx CPU under gzip | Compression level or concurrency too high | Lower `gzip_comp_level`, restrict MIME/routes, or add CPU resources |
| High memory with large buffers | Many concurrent large responses allocate buffers | Lower buffer budget or apply selectively per location |
| Wide RPS swings across runs | Insufficient warm-up, competing CPU load, saturated load generator, or noisy network | Stabilize environment, run at least three iterations, take median |
| `wrk` reports socket errors | Load generator or Nginx/backend hit limits | Check errors on both client and server; lower concurrency to locate saturation point |
| `nginx -t` passes yet reload changes nothing | Mounted file differs from edited file or requests hit another container/port | Verify mount paths, `nginx -T`, target container, and URL |

If a benchmark is bound by API CPU, increasing `worker_connections` or Nginx buffers will not make the backend process faster. Clearly isolate proxy, backend, and load-generator bottlenecks before changing production.

## 13. Practice Exercises With Suggested Answers

### Exercise 1 — Rough Capacity Calculation

An Nginx instance has 2 workers and `worker_connections 1024`. Estimate maximum concurrent proxied requests assuming each request requires one client socket and one upstream socket.

**Hint:** Rough estimate is 2 × 1024 / 2 = 1024 concurrent proxied requests, before subtracting idle connections and other sockets. Actual capacity still depends on file descriptors and OS limits.

### Exercise 2 — Upstream Keepalive Not Working

After setting `keepalive 64`, `/diag` still frequently reports changing remote ports.

**Hint:** Check `proxy_http_version 1.1`, `proxy_set_header Connection ""`, upstream keepalive, and backend idle timeouts. A single port change alone is inconclusive; send sequential requests through the same worker.

### Exercise 3 — Insufficient Worker Connections

When running `wrk -c300`, Nginx logs `worker_connections are not enough`.

**Hint:** Determine worker count and sockets used per proxied request. Increase `worker_connections` and file descriptor limits within container/OS caps, then re-test while stepping concurrency up gradually.

### Exercise 4 — Buffering and Slow Clients

A client downloads a large file slowly, causing the backend to hold the connection for a long time.

**Hint:** Compare `proxy_buffering on` versus `off` using the same payload and `curl --limit-rate`. When enabled, Nginx can buffer the response and free the upstream sooner; monitor memory and temporary files.

### Exercise 5 — Oversized Buffers Causing Memory Pressure

You enlarge `proxy_buffers` globally and Nginx memory spikes under high concurrency.

**Hint:** Buffer budget multiplies by concurrent responses. Lower buffer count/size or scope it only to routes returning large responses; do not enlarge defaults globally for every endpoint.

### Exercise 6 — Missing gzip Header

The client sends `Accept-Encoding: gzip`, yet the JSON response lacks `Content-Encoding`.

**Hint:** Check `gzip on`, `gzip_types application/json`, `gzip_min_length`, Content-Length, response status, and `gzip_proxied` when responses come from upstreams.

### Exercise 7 — Gzip Saves Bytes Yet Raises Latency

RPS drops and Nginx CPU saturates after enabling gzip.

**Hint:** Compression trades CPU for bandwidth. Try a lower compression level, compress only large responses, or evaluate whether network bandwidth was actually a bottleneck.

### Exercise 8 — Strong Local Results, Flat Production Results

Local benchmarks boost RPS yet production metrics do not move.

**Hint:** Compare TLS, network RTT, CDN/LB layers, payload mix, CPU quotas, and backend concurrency. A local lab measures only a simplified topology.

### Exercise 9 — Unfair Comparison

Baseline used `/health` at 20 connections while tuned used `/payload` at 100 connections.

**Hint:** Re-run with identical endpoint, payload, threads, connections, duration, and warm-up conditions. Change only the configuration group under evaluation.

### Exercise 10 — Choosing a Production Configuration

Tuned increases RPS by 15% yet p99 rises 40% and Nginx CPU hits 95%.

**Hint:** Never decide solely on RPS. Check p99 SLOs, lower compression levels or buffer/concurrency settings, and re-test to find a balanced operating point.

## 14. Completion Checklist

- [ ] Docker Compose successfully starts API and Nginx.
- [ ] Only Nginx publishes a port to the host; API exposes only inside the Docker network.
- [ ] Baseline config passes `nginx -t`.
- [ ] `/health`, `/payload`, and `/diag` all return expected responses.
- [ ] Ran warm-up and at least three baseline measurements.
- [ ] Recorded RPS, latency percentiles, and socket errors.
- [ ] Measured worker capacity/upstream keepalive phase independently.
- [ ] Verified upstream keepalive via `/diag`.
- [ ] Compared buffering on/off with a slow client.
- [ ] Recorded memory and temporary-file behavior on large responses.
- [ ] Verified `Content-Encoding: gzip` and `Vary: Accept-Encoding`.
- [ ] Measured bytes and CPU with gzip enabled.
- [ ] Ran combined config under the identical workload as baseline.
- [ ] Determined whether the load generator or backend became the bottleneck.
- [ ] Saved baseline config for rollback readiness.
- [ ] Did not extrapolate production outcomes from a single local benchmark.

## 15. Summary

This lab used the same API and workload to compare Nginx before and after tuning. Three change groups affect different segments of the request path:

1. **Connections:** `worker_processes`, `worker_connections`, client keepalive, and upstream keepalive determine how many connections Nginx can hold and how sockets are reused.
2. **Buffering:** `proxy_buffering` and buffer sizes govern how Nginx receives upstream responses and delivers them to slow clients, trading memory and disk I/O.
3. **Compression:** gzip reduces transmitted bytes for eligible content while consuming CPU; measure both bytes and latency/CPU.

Benchmarks are meaningful only when endpoint, payload, concurrency, duration, and environment stay constant. Read requests/sec alongside p95/p99, socket errors, CPU, and memory to identify bottlenecks. A good configuration meets system SLOs and resource budgets, not merely maximizing a single metric.

**Official References:**

- [Nginx — Worker processes and connections](https://nginx.org/en/docs/ngx_core_module.html#worker_connections)
- [Nginx — Upstream keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [Nginx — Proxy buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)
- [Nginx — Proxy buffer directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffers)
- [Nginx — Gzip module](https://nginx.org/en/docs/http/ngx_http_gzip_module.html)
- [Docker Compose — Resource and service configuration](https://docs.docker.com/reference/compose-file/services/)
- [wrk — HTTP benchmarking tool](https://github.com/wg/wrk)
