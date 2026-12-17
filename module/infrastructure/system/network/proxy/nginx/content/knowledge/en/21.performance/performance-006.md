# sendfile, tcp_nopush, and tcp_nodelay in Data Serving

## 1. Why Does the File Delivery Path Need Optimization?

In the **NETWORK_PROXY_NGINX** module, Nginx both serves static files and forwards responses from upstreams. For websites with many images, CSS, JavaScript, downloadable files, or large responses, how data moves from the filesystem to the socket can impact CPU, throughput, and latency.

The module teaches practical Nginx configuration as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; extensions cover caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting. Understanding the data delivery path helps learners pick appropriate performance settings for each response type across those architectures.

Nginx provides three directives commonly used together:

- **sendfile**: allows Nginx to use the `sendfile` system call to transfer file data directly to a socket, avoiding reading the file into user space and writing it back out through another system call.
- **tcp_nopush**: uses `TCP_CORK` on Linux and `TCP_NOPUSH` on FreeBSD; helps pack headers and file data into more suitable transmissions when `sendfile` is active.
- **tcp_nodelay**: enables `TCP_NODELAY` to avoid Nagle's algorithm holding small writes while waiting to coalesce data, useful for connections needing fast responsiveness.

You can visualize the file transfer path:

```text
                 NGINX worker
                      |
                      | sendfile()
                      v
                Kernel page cache
                      |
                      | socket send queue
                      v
                 TCP/IP stack
                      |
                      v
                NIC / network
                      |
                      v
                    Client
```

These directives address different parts of the delivery path. **sendfile** optimizes transferring files from kernel to socket; **tcp_nopush** influences how data is packetized; **tcp_nodelay** reduces latency when sending small segments. They do not make the backend process faster, do not expand NIC bandwidth, and do not fix a slow upstream.

This lesson explains the mechanisms, how the directives interact, the impact of HTTP keepalive and TLS, and how to measure performance with a repeatable lab.

After this lesson, learners can:

1. Explain `sendfile` and the benefit of avoiding user-space read/write round-trips.
2. Distinguish `TCP_NOPUSH`/`TCP_CORK` from `TCP_NODELAY` and Nagle's algorithm.
3. Explain why `tcp_nopush` only matters when `sendfile` is used.
4. Understand the stages at which Nginx enables `TCP_NODELAY` on an HTTP connection.
5. Configure `sendfile`, `tcp_nopush`, `tcp_nodelay`, and `sendfile_max_chunk` in the proper contexts.
6. Distinguish static file paths from dynamically generated or proxied responses.
7. Recognize the effects of TLS, HTTP/2, HTTP/3, and network offloads.
8. Measure throughput, latency, packetization, and CPU before/after config changes.
9. Diagnose cases where enabling optimizations produces no gain or increases latency.

## 2. How Does sendfile Work?

### 2.1. Traditional Path Through User Space

If an application reads a file with `read` and sends it with `write`, the conceptual path is:

```text
Disk / page cache
       |
       | read()
       v
Kernel buffer
       |
       | copy to user space
       v
NGINX worker buffer
       |
       | write()/send()
       v
Kernel socket buffer
       |
       v
TCP/IP stack -> NIC -> Client
```

Data can be copied across multiple memory regions and require multiple switches between kernel space and user space. The OS may still use the page cache so physical disk reads aren't needed on every request, yet the worker still performs the read and write steps.

### 2.2. Path with sendfile

For eligible files, Nginx can instruct the kernel to transfer data directly from a file descriptor to a socket:

```text
Disk / page cache
       |
       | sendfile(file_fd, socket_fd, ...)
       v
Kernel socket path
       |
       v
TCP/IP stack -> NIC -> Client
```

Common benefits:

- Reduces copying data through user space.
- Reduces the number of `read`/`write` operations executed by the worker.
- Lowers CPU usage for large file transfer workloads.
- Leverages the kernel page cache.
- Frees the worker from manually copying data chunks between buffers.

This is commonly referred to as an application-level zero-copy path, though it should not be understood as meaning data undergoes zero copies or processing inside the kernel, drivers, NIC, or hardware. Results depend on OS, filesystem, drivers, sockets, and protocol.

### 2.3. Enabling sendfile in Nginx

The directive:

```nginx
sendfile on;
```

can be placed in the **http**, **server**, or **location** context. Example:

```nginx
http {
    sendfile on;

    server {
        listen 8080;
        server_name files.lab.test;

        root /srv/www/site;
    }
}
```

The default for `sendfile` is **off**. You can enable it in the `http` context broadly, then override it in a `server` or `location` if a specific route has different characteristics.

If a response is generated entirely in memory by an application, `sendfile` does not turn dynamic data into a file. For proxied responses buffered to a temporary file or responses read from a cache file, whether `sendfile` is used depends on Nginx's exact processing path.

### 2.4. sendfile Does Not Make Every Request Faster

The biggest gains usually appear when serving large files or many static files. For small responses, bottlenecks may lie in:

- Application processing time.
- TLS handshakes or encryption.
- Round trips and network latency.
- Database or upstream.
- CPU, memory pressure, or context switching.
- Slow browser or client consumption.

If the workload consists primarily of small JSON payloads generated by an app, enabling `sendfile` may change almost nothing.

### 2.5. sendfile_max_chunk

The directive:

```nginx
sendfile_max_chunk 2m;
```

caps the amount of data transferred in a single `sendfile` call. The goal is to prevent a fast connection from monopolizing a worker for too long when sending a large file, giving the worker a chance to serve other connections.

The default has been **2m** since Nginx 1.21.4. Older versions had different defaults; check documentation for your exact deployed version.

This is not a limit on total file size or client transfer speed. A 100 MB file can still be transferred across multiple `sendfile` calls.

## 3. TCP and How Data Is Packed into Packets

### 3.1. TCP Is a Byte Stream

TCP provides an ordered stream of bytes. Boundaries between application `write` calls are not preserved as message boundaries on the receiving side.

A 1 KB write can be coalesced with the next write, split across multiple segments, or combined with other data depending on the stack, congestion window, MSS, buffering, and socket state.

Therefore, do not assume:

- One `write` equals exactly one TCP packet.
- One TCP packet equals one HTTP response.
- An HTTP header always fits inside one packet simply because a directive is enabled.
- A packet capture on loopback accurately reflects packets on a physical NIC.

### 3.2. MSS, MTU, and Segmentation

- **MTU** is the maximum packet size on a link.
- **MSS** is the maximum TCP payload in a single segment, typically smaller than MTU due to IP/TCP headers.
- **Segmentation** splits large data into suitably sized segments.
- **GSO/TSO** allows the kernel or NIC to split data into segments at a later stage.
- **GRO/LRO** can coalesce incoming packets upon receipt.

Offload features mean a packet capture at one point can display units larger than actual wire segments. When analyzing packetization, you must know whether you captured on a host, loopback, or physical interface and which offloads are enabled.

### 3.3. Nagle's Algorithm

Nagle's algorithm is designed to reduce small TCP segments. When unacknowledged data is already in flight, TCP may hold newly generated small chunks until an ACK arrives or enough data accumulates to send a fuller segment.

This reduces packet overhead, yet can sometimes raise latency for applications sending small messages that need rapid responses.

For example, an application sends a small header and then sends a chunk of data afterward. If the next send must wait for the ACK of the prior data, the application may observe unnecessary delay.

### 3.4. TCP_NODELAY

`TCP_NODELAY` disables Nagle's algorithm on a socket. When enabled, the stack does not hold small writes merely because unacknowledged data is in flight; data can be sent sooner.

In Nginx:

```nginx
tcp_nodelay on;
```

The default is **on**. The directive belongs in the **http**, **server**, and **location** contexts.

Nginx documentation notes that `TCP_NODELAY` is enabled when a connection transitions to keepalive state; it is also enabled for SSL connections, unbuffered proxying, and WebSocket proxying. Exact behavior depends on connection type and version.

`TCP_NODELAY` can lower latency for small payloads, but can also produce more small segments, increasing packet rates, interrupts, and network-layer overhead.

### 3.5. TCP_NODELAY Does Not Guarantee One Write Becomes One Packet

Enabling `TCP_NODELAY` only changes the socket's Nagle policy. The kernel can still:

- Coalesce or split data via other mechanisms.
- Wait on send conditions due to flow control or congestion control.
- Use GSO/TSO and other offloads.
- Be bounded by socket buffers or the receiver window.

Therefore, never use packet count alone as proof that `TCP_NODELAY` is better. Measure client-side latency, throughput, CPU, and packet rate together.

## 4. tcp_nopush and TCP_CORK/TCP_NOPUSH

### 4.1. The Problem When Sending Headers and File Bodies

When serving a static file, Nginx sends HTTP response headers and then sends the file body. If data is split into multiple small writes, the headers and start of the body can produce extra packets or overhead.

For large files, the goal is usually to:

- Coalesce response headers cleanly.
- Send the body in larger chunks, utilizing MSS.
- Avoid unnecessary small packets.
- Give the worker opportunities to serve other connections.

### 4.2. tcp_nopush

The directive:

```nginx
tcp_nopush on;
```

lets Nginx use **TCP_CORK** on Linux and **TCP_NOPUSH** on FreeBSD.

It allows Nginx to send response headers in one packet and the start of the file in fuller packets when using `sendfile`. This directive only takes effect when `sendfile` is used.

The default is **off**. Context: **http**, **server**, **location**.

### 4.3. TCP_CORK on Linux

`TCP_CORK` can defer emitting incomplete frames briefly or until the socket is uncorked, helping the application combine headers and payload before transmission.

Nginx uses this mechanism in its file-serving path to reduce small packets. The kernel still applies flush rules and timeouts; corking should not be thought of as holding data indefinitely.

### 4.4. TCP_NOPUSH on FreeBSD

FreeBSD provides the `TCP_NOPUSH` option with a similar goal for packing headers and file data. Implementation details differ from Linux, so do not assume both operating systems share identical limits or timing.

### 4.5. When Is tcp_nopush Useful?

It can help when:

- Nginx serves many static files.
- File bodies are large enough for coalescing to matter.
- `sendfile` is enabled and active on the connection.
- Packet rate or CPU overhead is part of the bottleneck.

It is less useful when:

- Responses are very small.
- Content is generated dynamically in chunks.
- `sendfile` is off or not applicable to the delivery path.
- The bottleneck is in the application, TLS, disk, or network.

## 5. Coordinating tcp_nopush and tcp_nodelay

### 5.1. Two Directives with Different Goals

| Directive | Mechanism | Primary Goal | Trade-off |
| --- | --- | --- | --- |
| `sendfile` | Kernel file-to-socket transfer | Reduce user-space copying | Depends on file path, OS, and TLS |
| `tcp_nopush` | `TCP_CORK`/`TCP_NOPUSH` | Coalesce headers and file data | May delay small data during corking phase |
| `tcp_nodelay` | `TCP_NODELAY` | Prevent Nagle from holding small data | Can increase small packets and overhead |

### 5.2. Both Can Be Enabled Together

A common static-file configuration:

```nginx
http {
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;
}
```

Do not think **tcp_nopush on** and **tcp_nodelay on** strictly contradict each other. They control different mechanisms. Nginx applies them at appropriate stages of data transmission and connection states; `TCP_CORK`/`TCP_NOPUSH` can pace packet emission while `TCP_NODELAY` governs Nagle.

The aim is to pack file data efficiently while still sending small payloads with low latency where needed.

### 5.3. Not the Optimal Trio for Every Workload

A site serving large downloads has a different profile from a small-JSON API, WebSocket, or streaming endpoint. Choose configuration based on response type and real measurements.

For example:

- Large static files: test `sendfile` and `tcp_nopush`.
- Small responses over keepalive: default `tcp_nodelay` is usually suitable.
- WebSockets: low latency needed, and Nginx applies `TCP_NODELAY` appropriately.
- Streaming: application buffering and flushing behavior may matter far more than changing `TCP_NODELAY` alone.
- HTTP/3: does not use TCP, so these TCP options do not govern QUIC transport.

## 6. Contexts, Defaults, and Overrides

### 6.1. Directive Table

| Directive | Default | Context | Conditions / Notes |
| --- | --- | --- | --- |
| `sendfile` | `off` | `http`, `server`, `location` | Enables `sendfile` syscall when file path supports it |
| `sendfile_max_chunk` | `2m` since 1.21.4 | `http`, `server`, `location` | Caps data per `sendfile` call |
| `tcp_nopush` | `off` | `http`, `server`, `location` | Effective only with `sendfile`; Linux/FreeBSD |
| `tcp_nodelay` | `on` | `http`, `server`, `location` | `TCP_NODELAY` on eligible connections |

### 6.2. Configuration Inheritance

You can configure them at the `http` context:

```nginx
http {
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;

    server {
        listen 8080;
        server_name static.example.test;

        location /downloads/ {
            root /srv/www;
        }

        location /special-stream/ {
            sendfile off;
            tcp_nopush off;
            tcp_nodelay on;
        }
    }
}
```

Directives can be overridden in lower contexts according to Nginx configuration rules. When a `location` uses different settings, inspect the effective config with **nginx -T** rather than reading only the main server file.

Do not place these HTTP directives inside **stream {}**. They belong to the HTTP core module; TCP proxies in `stream` have different directives and semantics.

### 6.3. Minimal Static-File Configuration

```nginx
http {
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;
    sendfile_max_chunk 2m;

    server {
        listen 8080;
        server_name files.lab.test;

        root /srv/www/files;

        location / {
            try_files $uri =404;
        }
    }
}
```

This is a starting point to benchmark, not a claim that this setup is always fastest. You must evaluate file sizes, concurrency, TLS, filesystem, and network path for your actual workload.

## 7. Impact of Proxy Buffering and Dynamic Responses

### 7.1. sendfile Does Not Control Proxy Buffering

In a reverse proxy, **proxy_buffering** determines whether Nginx reads upstream responses into buffers or forwards them with minimal buffering. **sendfile** governs how Nginx transfers files to clients when a file-backed path applies.

The two mechanisms do not replace each other.

Default proxy buffering example (typically on):

```nginx
location /api/ {
    proxy_pass http://app_backend;
    proxy_buffering on;
}
```

For streaming endpoints:

```nginx
location /events/ {
    proxy_pass http://app_backend;
    proxy_buffering off;
}
```

Disabling buffering lets upstream data reach clients sooner, yet also ties Nginx to the client's read speed longer and can increase held connections/resources. Choose according to route semantics.

### 7.2. Static Files vs. Dynamic Responses

| Response Type | `sendfile` | `tcp_nopush` | `tcp_nodelay` |
| --- | --- | --- | --- |
| Large files from disk | Can give clear gains | Can help coalesce headers/body | Still useful at eligible connection stages |
| Small CSS/JS/images | Usable | Gains may be small | Default usually fits |
| App-generated JSON | Usually not a direct `sendfile` path | Do not expect major gains | May affect small latency depending on connection |
| Memory-buffered proxy response | Depends on code path | Depends on whether `sendfile` runs | Follows socket state |
| Temp/cache-file-backed proxy response | Usable depending on path | May help if `sendfile` runs | Follows socket state |
| WebSocket | Not primary optimization | Not primary optimization | Low-latency small writes matter |
| HTTP/3 | TCP options N/A | N/A | N/A |

### 7.3. Streaming Requires Deliberate Flushing

Streaming apps can write small chunks incrementally. Nginx buffering, upstream buffering, framework flushing, TLS records, and TCP policy can all affect when clients receive data.

When real-time event delivery is required:

- Implement explicit application flushing.
- Check `proxy_buffering`.
- Check the `X-Accel-Buffering` header if used by the backend.
- Check heartbeats and timeouts.
- Measure time from backend write to client receipt.
- Never assume every `res.write()` equals one packet or immediate client delivery.

## 8. TLS, HTTP/2, and HTTP/3

### 8.1. TLS Adds an Encryption Step

With HTTPS, payloads must be encrypted into TLS records before transmission. Standard `sendfile` does not automatically mean Nginx can pass file data straight into a TLS socket bypassing encryption.

Whether `sendfile` works over TLS depends on Nginx version, TLS library, kernel, kTLS, and build options. Some versions support TLS `sendfile` via specialized features like **ssl_sendfile** when compatibility requirements are met.

Do not enable a TLS-specific directive merely because `sendfile on` sits in `http`. Check version docs and test on your exact kernel/OpenSSL/build.

### 8.2. HTTP/2 Still Runs on TCP

HTTP/2 typically runs over TCP + TLS. `TCP_NODELAY` and `TCP_CORK`/`TCP_NOPUSH` remain at the TCP transport layer, though HTTP/2 multiplexes multiple streams over one connection and adds its own flow control.

TCP packetization does not align with HTTP/2 frame or stream boundaries. Never use packet counts to infer HTTP/2 request counts.

### 8.3. HTTP/3 Runs on QUIC/UDP

HTTP/3 uses QUIC over UDP rather than TCP. Therefore:

- `TCP_NODELAY` does not govern HTTP/3.
- `TCP_CORK`/`TCP_NOPUSH` do not govern HTTP/3.
- `sendfile` remains an OS file-reading concept, though integration with QUIC/TLS follows different implementations.
- Measure and configure QUIC transport separately.

## 9. How to Benchmark in a Controlled Way

### 9.1. Define Hypotheses Before Changing Anything

For example:

- Hypothesis A: `sendfile` lowers CPU when Nginx serves large files.
- Hypothesis B: `tcp_nopush` reduces small packets for file responses.
- Hypothesis C: `tcp_nodelay` lowers chunk delivery delay on a streaming route.

Do not change all three directives simultaneously and guess which caused the difference.

### 9.2. Metrics to Measure

| Group | Metrics |
| --- | --- |
| Throughput | MB/s, requests/s, total bytes transferred |
| Latency | Time to first byte, p50, p95, p99, total time |
| CPU | CPU time, per-worker usage, system CPU |
| Memory | RSS, buffer usage, page cache pressure |
| Network | packets/s, bytes/s, retransmissions, RTT |
| Disk | Read throughput, IOPS, page cache hit/miss if measurable |
| Nginx | Active connections, request count, worker load |
| Backend | Upstream latency and request rate if proxying |

### 9.3. Establish a Baseline

Record:

- Nginx version and build options.
- OS/kernel, filesystem, and mount options.
- CPU, RAM, NIC, and link speed.
- Whether TLS is enabled.
- File sizes and file counts.
- Whether client is same host, same LAN, or remote network.
- Concurrent connection count.
- Warm/cold cache state.
- Full relevant Nginx configuration.

Without documenting the environment, benchmark results are hard to compare or reproduce.

### 9.4. Change One Variable at a Time

A simple matrix:

| Run | `sendfile` | `tcp_nopush` | `tcp_nodelay` | Goal |
| --- | --- | --- | --- | --- |
| A | off | off | on | Baseline |
| B | on | off | on | Measure `sendfile` impact |
| C | on | on | on | Measure adding `tcp_nopush` |
| D | on | on | off | Test `tcp_nodelay` impact in suitable workload |

Keep client, file, concurrency, run duration, and environment constant. Run each configuration multiple times and compare medians and percentiles rather than relying on one run.

Run D is purely a controlled experiment; disabling `TCP_NODELAY` can affect different connection states and is not a clean isolated test if the workload lacks the small writes required.

### 9.5. Warm Cache vs. Cold Cache

The first file read may fetch data from storage; subsequent reads may be served from the kernel page cache. Throughput between the first and subsequent runs can differ substantially.

Explicitly state whether each run is warm or cold. Never drop system-wide page cache on production hosts for benchmarking. To measure cold cache, use a dedicated lab host or a dataset larger than RAM and document the method.

### 9.6. Do Not Benchmark on Loopback Alone

Loopback makes labs reproducible, yet lacks physical NICs, link congestion, and real network paths. GSO/GRO and loopback traits can make packet captures differ from physical interface traffic.

To evaluate production packetization and throughput, measure from a separate client across a physical interface and record link speed, RTT, offloads, and MTU.

## 10. Lab: Serving Static Files and Streaming Through Nginx

This lab uses Linux, Nginx, Node.js, and `curl`. All listeners bind only to loopback so no test ports are exposed externally.

### 10.1. Diagram

```text
Static client
     |
     v
NGINX 127.0.0.1:18083
     |
     +---- /files/payload.bin ---> filesystem + sendfile
     |
     +---- /stream --------------> Node.js 127.0.0.1:3203
                                      |
                                      +-- small timed chunks
```

| Component | Address |
| --- | --- |
| Nginx | `127.0.0.1:18083` |
| Node.js streaming backend | `127.0.0.1:3203` |
| Static directory | `/srv/nginx-io-lab` |
| Test host | `perf.lab.test` |

### 10.2. Create the Static File

```bash
sudo mkdir -p /srv/nginx-io-lab/files
sudo dd if=/dev/zero of=/srv/nginx-io-lab/files/payload.bin bs=1M count=64 status=progress
sudo chmod 755 /srv/nginx-io-lab
sudo chmod 755 /srv/nginx-io-lab/files
sudo chmod 644 /srv/nginx-io-lab/files/payload.bin
```

A 64 MiB file is large enough to observe file delivery paths. In real benchmarks, use realistic file contents and workload-appropriate sizes.

### 10.3. Create the Node.js Streaming Backend

Create **stream-server.js**:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  if (req.url !== "/stream") {
    res.writeHead(404, { "Content-Type": "text/plain" });
    res.end("not found\n");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/plain; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.flushHeaders();

  let count = 0;
  const timer = setInterval(() => {
    count += 1;
    res.write("chunk " + count + " at " + Date.now() + "\n");

    if (count >= 20) {
      clearInterval(timer);
      res.end();
    }
  }, 100);

  res.on("close", () => clearInterval(timer));
});

server.listen(3203, "127.0.0.1", () => {
  console.log("stream backend listening on 127.0.0.1:3203");
});
```

Run:

```bash
node stream-server.js
```

The backend emits 20 chunks roughly 100 ms apart. This is an illustrative model for observing streaming; exact client receipt timing also depends on buffering and the TCP stack.

### 10.4. Configure Nginx

Create a file included inside the **http** context:

```nginx
upstream stream_lab_backend {
    server 127.0.0.1:3203;
}

server {
    listen 127.0.0.1:18083;
    server_name perf.lab.test;

    root /srv/nginx-io-lab;

    sendfile on;
    sendfile_max_chunk 2m;
    tcp_nopush on;
    tcp_nodelay on;

    location /files/ {
        try_files $uri =404;
        default_type application/octet-stream;
    }

    location = /stream {
        proxy_pass http://stream_lab_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_read_timeout 10s;
    }
}
```

If the file is included inside an existing `http` context, do not wrap another `http` block around it. `sendfile`/`tcp_nopush`/`tcp_nodelay` can sit in `server` as shown; `upstream` must reside in the `http` context.

### 10.5. Validate Configuration

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo ss -lntp
```

Confirm Nginx binds loopback on port 18083 and Node.js on port 3203. Reload only after `nginx -t` succeeds.

### 10.6. Measure File Downloads

Run:

```bash
curl --noproxy '*' -o /dev/null --resolve 'perf.lab.test:18083:127.0.0.1' -w 'code=%{http_code} bytes=%{size_download} speed=%{speed_download}Bps ttfb=%{time_starttransfer}s total=%{time_total}s\n' http://perf.lab.test:18083/files/payload.bin
```

Repeat several times to observe differences between the first read and warm page cache reads. Record status, bytes, speed, time to first byte, and total time.

Try concurrent load with an available benchmark tool, e.g.:

```bash
wrk -t2 -c20 -d30s http://perf.lab.test:18083/files/payload.bin
```

Adjust concurrency to fit lab capacity. Do not treat a single loopback result as representative of a production network.

### 10.7. Compare sendfile on vs. off

Keep everything else identical, changing only:

```nginx
sendfile on;
```

to:

```nginx
sendfile off;
```

After each change, run `nginx -t` then reload. Execute multiple download runs with the same file, concurrency, and page cache state. Compare throughput, CPU, and latency.

If you see no difference, the workload may be constrained by loopback, other CPU work, the client, page cache, or file size. That does not prove `sendfile` is useless in other workloads.

### 10.8. Compare tcp_nopush

Keep **sendfile on**. Test both settings:

```nginx
tcp_nopush off;
```

and:

```nginx
tcp_nopush on;
```

Observe packet count, packet size, and CPU on an appropriate interface. Because loopback can be influenced by offloads and does not reflect physical NIC packets, better packetization tests should run from a separate client over a physical interface.

If `sendfile` is off, `tcp_nopush` has no effect for its intended purpose.

### 10.9. Observe Streaming and tcp_nodelay

Call:

```bash
curl --noproxy '*' -N --resolve 'perf.lab.test:18083:127.0.0.1' http://perf.lab.test:18083/stream
```

You should see chunk lines print incrementally instead of waiting for the entire body. Compare **tcp_nodelay on** and **off**, keeping **proxy_buffering off** and the same backend.

Use a client-side timer or packet capture to observe inter-chunk arrival times. One `res.write` does not necessarily produce one TCP packet. Inspect framework behavior and Nginx buffering before concluding `TCP_NODELAY` caused a difference.

### 10.10. Packet Capture

On Linux, you can capture loopback traffic:

```bash
sudo tcpdump -ni lo -s0 -w /tmp/nginx-io-lab.pcap 'tcp port 18083 or tcp port 3203'
```

Send a few requests, then stop capture with `Ctrl+C`. Inspect summary:

```bash
tcpdump -nn -r /tmp/nginx-io-lab.pcap
```

To assess actual packetization, repeat across a physical interface from a separate client. Check TSO/GSO/GRO and MTU; host packet captures may see packets before or after offloading.

### 10.11. Inspect Sockets and System Calls

Useful commands:

```bash
ss -ti
ss -lntp
sudo nginx -V
```

On Linux, `strace`/`perf` can be used in a lab environment to observe `sendfile` syscalls and CPU. Attach to the exact worker process, bound the measurement window, and avoid heavy tracing in production since tracing alters latency.

## 11. Symptom-Based Troubleshooting and Optimization

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `sendfile` enabled, yet CPU didn't drop | Workload isn't file-backed, TLS encryption, or bottleneck elsewhere | Identify response source; measure system/user CPU and syscalls |
| Large file downloads show no throughput gain | NIC/link, disk, client, or congestion is the bottleneck | Test from another client; inspect disk/network throughput |
| `tcp_nopush` makes no difference | `sendfile` is off or offloads mask packetization in capture | Check `sendfile`, interface, and GSO/TSO/GRO |
| Small responses are delayed | Buffering, Nagle, upstream, or application flush | Measure TTFB; check `tcp_nodelay` and `proxy_buffering` |
| Packet rate rises after `tcp_nodelay` | Small writes emitted earlier | Measure packets/s, CPU, and latency together |
| Worker held long by large file | Large `sendfile` chunks or slow client/connection | Check `sendfile_max_chunk` and active connections |
| HTTPS file delivery didn't improve | TLS encryption path skips regular `sendfile` | Check kTLS/TLS `sendfile` support in build |
| HTTP/3 unchanged when editing `tcp_nodelay` | QUIC does not use TCP | Confirm protocol and measure QUIC transport separately |
| First run slow, subsequent runs fast | Page cache warmed after first read | Note cold/warm state and filesystem cache |
| Loopback capture shows huge segments | GSO/GRO or loopback behavior | Capture on physical interface; inspect offloads |
| Streaming still buffers chunks until the end | Proxy buffering or app not flushing | Check `proxy_buffering`, `flushHeaders`, and `curl -N` |
| Config changed, behavior unchanged | `location`/`server` override or another included file | Run `nginx -T` and verify selected context |

### 11.1. Investigation Workflow

1. Determine whether the request is a static file, buffered proxy response, or app-generated dynamic data.
2. Confirm Nginx actually loaded the intended configuration with `nginx -T`.
3. Inspect file sizes, page cache, and filesystem.
4. Measure a baseline with identical client, concurrency, and protocol.
5. Change one directive at a time.
6. Compare throughput, p95/p99, CPU, packet rate, and retransmissions.
7. For TLS, verify the encryption path and kTLS support.
8. For HTTP/3, do not apply TCP conclusions.
9. Document OS/kernel, Nginx build, NIC, and offloads before concluding.

### 11.2. Verification Commands

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V
sudo ss -ti
sudo ss -lntp
sudo tail -n 100 /var/log/nginx/error.log
```

`nginx -T` may reveal internal configs; sanitize before sharing. `tcpdump`/`strace`/`perf` require appropriate privileges and can add overhead.

## 12. Deployment Principles

- Start from the actual workload: large files, small files, APIs, streaming, or WebSockets.
- Enable `sendfile` when Nginx serves compatible file paths and benchmarks confirm gains.
- Expect `tcp_nopush` to take effect only when `sendfile` is used.
- Keep `tcp_nodelay` at its default `on` unless measurements prove changing it helps.
- Use `sendfile_max_chunk` to avoid a single large transfer monopolizing a worker.
- Measure HTTPS separately from plain HTTP; do not assume zero-copy TLS.
- Do not use TCP options to tune HTTP/3.
- Never change multiple directives simultaneously during benchmarks.
- Measure from a client over a production-like network path; loopback is only an initial check.
- Track CPU, latency, throughput, and packet rate; never look at only one metric.
- Keep configurations tailored per workload instead of copying one parameter set into every `location` untested.

## 13. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| `sendfile` is absolute zero-copy from disk to NIC | False: it reduces user-space copies; kernel, driver, TLS, or NIC may still process/copy data |
| `sendfile` speeds up every response | False: helps compatible file paths most, does not speed up app logic |
| `tcp_nopush` works independently of `sendfile` | False: Nginx uses this mechanism only alongside `sendfile` |
| `tcp_nopush` and `tcp_nodelay` cannot be enabled together | False: they govern different mechanisms and Nginx applies them by stage |
| `tcp_nodelay` produces exactly one packet per write | False: TCP segmentation, buffering, and offloads still apply |
| `TCP_NODELAY` always increases throughput | False: can lower latency yet increase small packets and overhead |
| A loopback packet capture reflects the physical NIC | False: offloads and loopback behavior distort observations |
| `sendfile on` guarantees zero-copy HTTPS | False: TLS requires encryption; `sendfile` support depends on kTLS and build |
| `tcp_nodelay` optimizes HTTP/3 | False: HTTP/3 uses QUIC over UDP, not TCP |
| `proxy_buffering off` equals `tcp_nodelay on` | False: one controls proxy buffering, the other controls TCP |
| `sendfile_max_chunk` caps file size | False: it caps bytes transferred per `sendfile` call |
| Low TTFB proves good throughput | False: also measure total time, throughput, and concurrency |

## 14. Practice Exercises

### Exercise 1 — Describe the Delivery Paths

Draw two paths: reading a file via `read`/`write` and transferring a file via `sendfile`. Mark steps crossing user space and kernel space, and explain why `sendfile` can reduce CPU.

### Exercise 2 — Distinguish the Three Directives

Explain the roles of `sendfile`, `tcp_nopush`, and `tcp_nodelay`. Give one workload example well suited for each directive and one scenario where they make no significant difference.

### Exercise 3 — Packet Behavior

An application calls `write` three times with 100-byte payloads. Explain why you cannot conclude the receiver will observe exactly three TCP packets. Note the effects of Nagle, `TCP_NODELAY`, MSS, and offloads.

### Exercise 4 — Static Server Configuration

Write an Nginx server serving files from a document root with `sendfile on`, `tcp_nopush on`, `tcp_nodelay on`, and `sendfile_max_chunk 2m`. Explain the context of each directive.

### Exercise 5 — Streaming Response

Build a backend emitting 20 small chunks periodically. Configure `proxy_buffering off` and measure when the client receives each chunk. Compare `tcp_nodelay on`/`off` and explain the limits of the measurement.

### Exercise 6 — Benchmark sendfile

Measure large file downloads with `sendfile` on and off. Keep concurrency, file, and page cache state constant. Report throughput, CPU, TTFB, p95, and total time.

### Exercise 7 — tcp_nopush and Packet Capture

Compare `tcp_nopush on`/`off` with `sendfile` enabled. Capture on an appropriate interface, examine segment sizes, and explain the impact of GSO/TSO/GRO.

### Exercise 8 — TLS and HTTP/3

Explain why plain HTTP benchmark results cannot be applied directly to HTTPS or HTTP/3. List the components that must be verified before optimizing.

### Exercise 9 — Bottleneck Analysis

A 100 MB file downloads at low throughput despite `sendfile on`. List hypotheses and an inspection order covering disk, page cache, CPU, NIC, client, RTT, congestion, and TLS.

### Acceptance Criteria

- Accurately explain `sendfile` mechanics and zero-copy limits.
- Distinguish `TCP_NOPUSH`/`TCP_CORK` from `TCP_NODELAY`/Nagle.
- Understand why `tcp_nopush` requires `sendfile`.
- Configure proper contexts and know defaults for each directive.
- Distinguish static files, dynamic responses, and proxy buffering.
- Recognize TLS, HTTP/2, HTTP/3, and offload constraints.
- Design benchmarks with baselines and change one variable at a time.
- Measure throughput, latency, CPU, and packet rate.
- Diagnose cases where a config change yields no improvement.

## 15. Official References

- [NGINX Core Module — sendfile](https://nginx.org/en/docs/http/ngx_http_core_module.html#sendfile): enable/disable `sendfile`.
- [NGINX Core Module — sendfile_max_chunk](https://nginx.org/en/docs/http/ngx_http_core_module.html#sendfile_max_chunk): limit data per `sendfile` call.
- [NGINX Core Module — tcp_nopush](https://nginx.org/en/docs/http/ngx_http_core_module.html#tcp_nopush): `TCP_NOPUSH`/`TCP_CORK` for file transfers.
- [NGINX Core Module — tcp_nodelay](https://nginx.org/en/docs/http/ngx_http_core_module.html#tcp_nodelay): `TCP_NODELAY` on connections.
- [NGINX HTTP Proxy Module — proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering): buffering upstream responses.
- [Linux sendfile(2)](https://man7.org/linux/man-pages/man2/sendfile.2.html): system call transferring data between file descriptors.
- [Linux tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html): `TCP_NODELAY` and `TCP_CORK`.
- [RFC 9293 — Transmission Control Protocol](https://www.rfc-editor.org/rfc/rfc9293): TCP specification.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HTTP/2 over TCP.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP/3 over QUIC.