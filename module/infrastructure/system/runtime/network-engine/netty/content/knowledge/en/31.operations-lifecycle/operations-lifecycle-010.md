# CPU, RAM, and Socket Limits When Running in Containers

A Netty application can handle thousands of concurrent connections, yet that capacity is always bounded by the resources granted to its container. When CPU is throttled, EventLoops process slowly and latency spikes. When memory exceeds cgroup limits, the kernel can kill the JVM even when the heap is not full. When file descriptors or ephemeral source ports run out, the application cannot open additional connections even if the host still has spare CPU and RAM.

This lesson explains how to read container resource limits, budget JVM and Netty memory, configure appropriate EventLoop and socket counts, and diagnose incidents in Docker or Kubernetes environments. Examples focus on TCP client/server applications; the principles around CPU, memory, and file descriptors apply to UDP as well.

## 1. Viewing Resources Across Three Layers

When operating Netty in containers, distinguish three related layers:

| Layer | Resources to Monitor | When Exhausted |
|---|---|---|
| JVM and Netty | CPU visible to JVM, heap, direct buffers, threads, task queues | Slow EventLoops, allocation failures, `OutOfMemoryError`, rising latency |
| Container and cgroup | CPU quota, memory limit, process/thread limits if enforced | CPU throttling or container OOM kill |
| Kernel and network namespace | File descriptors, socket buffers, TCP queues, source ports | Unable to open sockets, connection refusals, or dropped packets |

These layers are not accounted for identically. `-Xmx` only caps the Java heap; it is not the container's total RAM limit. The CPU count returned by `Runtime.availableProcessors()` must also be verified against actual CPU limits. Likewise, the target connection count must stay below the file descriptor limit while accounting for auxiliary sockets and other resources.

A solid operational workflow starts by reading limits from the running container, configuring JVM/Netty to fit those limits, and observing telemetry as load increases.

## 2. CPU Limits and Choosing EventLoops

### 2.1 CPU Request, CPU Limit, and Throttling

In Kubernetes, `resources.requests.cpu` guides scheduler Pod placement and establishes relative CPU shares. `resources.limits.cpu` sets the cap on CPU usage. In Docker, `--cpus` is typically translated into CFS quota and period. Consequently, a container may see many host CPUs while only being permitted to consume a fraction of CPU time.

With cgroup v2, common files under `/sys/fs/cgroup` include:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
```

`cpu.max` has the form `quota period`, in microseconds. For example:

```text
200000 100000
```

A quota of 200,000 microseconds per 100,000-microsecond period corresponds to at most roughly two CPUs. The value `max 100000` indicates no quota is enforced at that cgroup level. `cpu.stat` exposes counters such as `nr_throttled` and `throttled_usec`; if these rise rapidly under load, the container is being throttled for CPU time.

On cgroup v1, the corresponding files are typically `cpu.cfs_quota_us`, `cpu.cfs_period_us`, and `cpu.stat`. Actual mount paths vary by runtime and namespace configuration, so identify the container's cgroup mount before concluding a file does not exist.

CPU throttling typically manifests as periodic latency spikes, flat throughput despite rising requests, and prolonged EventLoop callback execution times. A host machine may still report low overall CPU utilization while a specific container has exhausted its allocated quota.

### 2.2 Sizing EventLoops by Quota and Workload Type

Netty uses EventLoops to process I/O and Channel-bound callbacks. One EventLoop normally serves multiple Channels; there is no need for one thread per connection. However, a long-running callback pins the EventLoop and delays other Channels served by that thread.

Netty chooses its default thread count based on the processor count visible to the JVM and system properties for the version in use. Do not assume that number matches the CPU quota. Verify that the JDK supports cgroup awareness, check `Runtime.getRuntime().availableProcessors()` inside the container itself, and configure explicitly when needed. On supporting JDKs, `-XX:ActiveProcessorCount=N` can adjust the processor count visible to the JVM; set this only after cross-checking against the deployment quota.

Example configuring I/O thread count via an application property:

```java
int ioThreads = Integer.getInteger(
    "app.netty.io-threads",
    Math.max(1, Runtime.getRuntime().availableProcessors())
);

EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup(ioThreads);

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class);
```

You can pass `-Dapp.netty.io-threads=2` at launch to match the environment. Numbers in this example only illustrate configuration mechanics; appropriate EventLoop counts must be determined via load testing against the real quota, connection count, and CPU processing weight.

Selection guidelines:

- For primarily I/O-bound workloads, one EventLoop can manage many connections. Adding threads will not automatically raise throughput if CPU quota is already saturated.
- For CPU-heavy callbacks, adding EventLoops can worsen CPU contention and throttling. Measure callback duration and consider moving computation to a bounded-size dedicated executor.
- Never run synchronous queries, long lock waits, synchronous file I/O, or blocking remote calls on the EventLoop.
- Keep executor queues bounded. A large pool with an unbounded queue can turn CPU overload into growing RAM consumption and latency.

For instance, a handler needing blocking or heavy computation can be attached to a `DefaultEventExecutorGroup`:

```java
DefaultEventExecutorGroup businessGroup =
    new DefaultEventExecutorGroup(4);

pipeline.addLast(businessGroup, new BusinessHandler());
```

Pool size and queues must be bounded to match load, and the group must be closed when the application stops. Moving a handler to another executor also requires considering execution ordering and thread safety of any state the handler shares.

## 3. Budgeting RAM for JVM and Netty

### 3.1 Container Memory Limit Differs from Heap

Containers have total memory capped by cgroups. The JVM uses multiple non-heap regions, and the kernel may also charge portions of socket memory against the cgroup memory budget. Thus, a container can be OOM-killed while the heap still has free space.

With cgroup v2, inspect:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

`memory.max` is the limit, `memory.current` is current usage. `memory.events` records events like `oom` and `oom_kill`. `memory.stat` breaks memory down by category; on supported kernels, the `sock` field reveals socket memory charged to the cgroup. On cgroup v1, common names are `memory.limit_in_bytes`, `memory.usage_in_bytes`, and `memory.failcnt`.

When a container is terminated by the OOM killer, JVM logs may show no `OutOfMemoryError` because the kernel kills the process before the JVM handles an allocation failure. Correlate container status, cgroup events, and platform logs.

### 3.2 Components That Must Enter the Budget

Memory budgeting must account for at least the following components:

| Component | Source of Usage | How to Monitor or Control |
|---|---|---|
| Java heap | Objects, collections, session state, and application data | `-Xms`, `-Xmx`, heap metrics, GC logs |
| Direct buffers | Direct `ByteBuffer`s and off-heap buffer allocation paths | Direct memory metrics, `BufferPoolMXBean`, appropriate JVM limits |
| Netty `ByteBuf` | Heap or direct buffers managed by Netty allocators | `PooledByteBufAllocator` metrics, allocator config, leak detection during debugging |
| Metaspace and code cache | Class metadata, JIT compiled code | JVM memory metrics, limiting flags when justified |
| Thread stacks | Stacks of EventLoops, executors, and other JVM threads | Thread count, `-Xss`, thread dumps |
| Native memory | JNI, TLS/OpenSSL, native libraries, and JVM internal structures | Native memory tracking if enabled, RSS, and OS tools |
| Socket buffers | TCP or UDP send/receive buffers in the kernel | Socket metrics, `ss`, `memory.stat` if available |

`-Xmx` only bounds heap. `-XX:MaxDirectMemorySize` applies to the JVM's direct buffer mechanism; Netty's direct memory allocation paths also depend on Netty version and platform native/Unsafe capabilities. Therefore, never treat a single JVM flag as the ceiling for total application RSS. Monitor Netty's allocator and confirm actual limits by load testing in the exact deployment image.

Netty typically uses pooled allocators to reuse buffers. Memory retained by the pool may not shrink immediately when traffic drops; that alone does not prove a leak. Distinguish pool-held memory kept for reuse from buffers with unintended retained references. If `ByteBuf`s are not released along their lifecycle, direct memory can grow steadily and pressure the container.

### 3.3 Choosing Heap and Direct Memory with Headroom

Never set `-Xmx` equal to the entire memory limit. Leave room for direct buffers, metaspace, code cache, thread stacks, native libraries, socket buffers, and headroom for load fluctuations.

Illustrative example for a container with a 1 GiB memory limit:

| Budget Item | Initial Estimate |
|---|---:|
| Maximum Java heap | 384 MiB |
| Expected direct buffers | 128 MiB |
| Remaining headroom | 512 MiB |

The remaining 512 MiB must cover metaspace, code cache, thread stacks, native memory, socket buffers, and safety margin. This is not a universal default for every app; adjust based on RSS, allocator metrics, connection counts, and GC behavior under load tests. For workloads with many connections or large payloads, socket buffers and direct `ByteBuf`s can take a substantial share.

An illustrative flag set for a measured environment could be:

```bash
java \
  -Xms384m -Xmx384m \
  -XX:MaxDirectMemorySize=128m \
  -Xss512k \
  -Dapp.netty.io-threads=2 \
  -jar application.jar
```

Values must be verified on your exact JDK, Netty version, and OS. Lowering `-Xss` too aggressively can trigger `StackOverflowError`; adding threads increases total stack memory. Adjust only after measuring thread counts and stack depth requirements.

### 3.4 Controlling Buffers and Backpressure

Memory consumed by a connection is not just the payload currently being processed. It can include receive buffers, send buffers, frames awaiting decoding, data sitting in application queues, and associated objects. Allowing queues to grow unbounded turns downstream slowness into memory growth proportional to connection count.

Set frame size limits during decoding, cap in-flight requests per connection, and bound work queues. For writes, use write buffer watermarks to detect Channels accumulating data:

```java
WriteBufferWaterMark waterMark =
    new WriteBufferWaterMark(32 * 1024, 64 * 1024);

ServerBootstrap bootstrap = new ServerBootstrap()
    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK, waterMark);
```

Low/high watermark values must match message sizes and connection counts. When `channel.isWritable()` returns `false`, the application must reduce or pause generating more data; it can resume when `channelWritabilityChanged` fires and the Channel becomes writable again. Watermarks do not automatically bound every queue created by the application, so business-layer bounds are still necessary.

For TCP, backpressure can propagate to the sender by pausing reads or throttling write rates. For UDP, there is no end-to-end flow control equivalent to TCP; applications must rate-limit, cap datagram sizes, and define a policy when receivers fall behind.

## 4. File Descriptors and Socket Limits

### 4.1 Every Connection Consumes a File Descriptor

On Linux, a socket is a file descriptor. A TCP server needs a descriptor for the listening socket and generally one descriptor per accepted connection. Clients also use descriptors for each outbound connection. The process also needs descriptors for logs, config files, metrics, DNS, or other resources.

A key process-level limit is `RLIMIT_NOFILE`, commonly inspected via:

```bash
cat /proc/1/limits
ls /proc/1/fd | wc -l
```

Replace `1` with the JVM's PID if the JVM does not run as PID 1. Where `lsof` is installed, `lsof -p <PID>` helps categorize descriptors. Do not rely solely on `ulimit -n` from another shell: check the limits of the Java process itself.

Budget connections against the descriptor limit:

```text
Required FDs = listening sockets
             + open TCP/UDP connections
             + outbound connections
             + files and auxiliary descriptors
             + operational headroom
```

For example, if `nofile` is 8192, do not design the application to stay pinned at 8192 sockets. Leave room for logs, metrics, DNS, admin connections, and brief spikes. If the application acts as both server and client, sum sockets on both sides.

In Docker, limits can be configured at container creation:

```bash
docker run \
  --cpus=2 \
  --memory=1g \
  --ulimit nofile=8192:8192 \
  my-netty-service:latest
```

These values are examples only. Runtime, deployment policies, and host limits can affect actual values; inspect `/proc/<PID>/limits` after the container starts.

### 4.2 Ephemeral Source Ports and Outbound Connections

When opening an outbound TCP connection, the kernel selects an ephemeral source port unless the application explicitly binds one. This port range can be inspected via:

```bash
cat /proc/sys/net/ipv4/ip_local_port_range
```

With many concurrent connections to the same destination, available ephemeral ports, source IP addresses, and how NAT maps connections can become bottlenecks. Connections in `TIME_WAIT` can also pressure connection-tuple reuse. This is a common reason clients fail to open new connections even before hitting the FD limit.

Application-layer measures are usually more effective than arbitrarily tweaking sysctls:

- Reuse connections and use bounded connection pools.
- Set explicit connect timeouts, request timeouts, and connection-closing policies.
- Avoid continuously opening and closing large volumes of short-lived connections to the same endpoint.
- Bound concurrent connections and connection creation rates.
- Check NAT or conntrack limits in infrastructure when clients run behind NAT.

Do not change host-wide TCP parameters such as `tcp_tw_reuse` based on generic advice without understanding the kernel, network namespaces, and system compatibility requirements.

### 4.3 Backlog and Socket Buffers

`SO_BACKLOG` specifies the queue length of completed-handshake connections waiting for the application to `accept`. The effective value is also bounded by `net.core.somaxconn`. The SYN queue has its own mechanism and parameters, such as `net.ipv4.tcp_max_syn_backlog`. A larger backlog helps absorb short bursts; it does not raise sustained EventLoop processing capacity and does not cap total active connections.

Example server configuration:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .option(ChannelOption.SO_BACKLOG, 256)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_RCVBUF, 64 * 1024)
    .childOption(ChannelOption.SO_SNDBUF, 64 * 1024);
```

Socket options must match the workload. `SO_RCVBUF` and `SO_SNDBUF` sizes are also subject to kernel limits and autotuning; the value requested by the application does not necessarily equal the actual kernel value. Increasing buffers can boost throughput on some links but also raises potential RAM usage per socket. Across thousands of connections, adding even a few dozen KiB per connection can generate substantial memory consumption.

For UDP, `SO_RCVBUF` affects how many datagrams can wait for the application to read. If EventLoops fall behind, the receive queue can fill up and drop datagrams. Monitor packet drops, read rates, and handler processing capacity.

## 5. Putting Limits into Deployment Configuration

Example Kubernetes manifest declaring requests and limits:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: netty-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: netty-service
  template:
    metadata:
      labels:
        app: netty-service
    spec:
      containers:
        - name: app
          image: my-netty-service:latest
          resources:
            requests:
              cpu: "1"
              memory: "768Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-Xms384m -Xmx384m -XX:MaxDirectMemorySize=128m -Dapp.netty.io-threads=2"
```

This manifest illustrates tying container limits to JVM flags. Adjust requests/limits according to measured load and cluster policy. A CPU request does not guarantee the container always gets that exact CPU at every moment; the CPU limit is the quota ceiling. The memory limit is a critical boundary because exceeding it can trigger an OOM kill.

Never raise memory limits or CPU limits merely to mask an unbounded queue, a `ByteBuf` leak, or blocking callbacks. Before raising limits, determine which component consumes the resource and whether usage grows with connection count or over time.

## 6. Observing and Diagnosing Inside Containers

The following commands help compare configuration against actual state. Depending on the image, tools like `ss`, `ps`, `lsof`, or `top` may not be installed; in that case gather metrics from the node or platform observability tools.

| Question | Command or Metric | Interpretation |
|---|---|---|
| What is the container's CPU quota? | `cat /sys/fs/cgroup/cpu.max` | Reads cgroup v2 quota/period |
| Is CPU throttling happening? | `cat /sys/fs/cgroup/cpu.stat` | Track `nr_throttled`, `throttled_usec` over time |
| How much RAM is used? | `cat /sys/fs/cgroup/memory.current` | Compare against `memory.max` |
| Were there OOM events? | `cat /sys/fs/cgroup/memory.events` | Check `oom` and `oom_kill` |
| How many sockets exist? | `ss -s` | Overview of socket states |
| Are there many TIME_WAIT connections? | `ss -tan state time-wait` | Spot pressure from outbound connection churn |
| How many FDs are open? | `ls /proc/<PID>/fd | wc -l` | Compare with process `Max open files` |
| Does kernel report socket stats? | `cat /proc/net/sockstat` | Inspect sockets and related memory by protocol |

In containers using cgroup v2, also inspect `memory.stat` for the `sock` field. On Kubernetes, correlate in-container metrics with Pod status and node events. In Docker, `docker stats` gives a useful high-level view but does not replace reading cgroup files and JVM metrics.

### Scenario A: Rising Latency and Increasing CPU Throttling

1. Read `cpu.max` to confirm the quota.
2. Sample `cpu.stat` twice over an interval while load grows; compare the growth rate of `nr_throttled` and `throttled_usec`.
3. Inspect EventLoop counts, executor thread counts, and callback durations. Identify any blocking handlers or heavy computation on EventLoops.
4. Load test with controlled quota and EventLoop count. Raise CPU or alter thread count only when metrics confirm CPU is the bottleneck.

### Scenario B: Container OOM-Killed Even Though Heap Is Not Full

1. Check `memory.events`, `memory.current`, and `memory.max`.
2. Compare heap, direct buffers, allocator metrics, thread count, and JVM RSS.
3. Check connection counts, socket buffer sizes, write queues, and held `ByteBuf` counts.
4. If memory grows over time, audit `ByteBuf` lifecycles and application queues. If memory scales with connection count, measure memory cost per connection and bound connection count.
5. Tune heap/direct/native budgets or memory limits based on measurements, then run sustained load tests to verify trends.

### Scenario C: Unable to Open New Connections

1. Read `/proc/<PID>/limits` and count `/proc/<PID>/fd` to verify `nofile`.
2. Use `ss -s`, `ss -tan`, and `/proc/net/sockstat` to inspect socket counts and states.
3. For outbound clients, check `ip_local_port_range`, `TIME_WAIT` counts, source IPs, and NAT/conntrack limits.
4. For servers, check backlog, `somaxconn`, SYN queues, and `accept` rate.
5. Fix application-level causes such as unbounded connection pools, rapid connection churn, or failing to close Channels promptly; then confirm descriptor and ephemeral port headroom.

## 7. Pre-Release Limit-Setting Workflow

1. **Measure target load:** define concurrent connections, connection open rate, throughput, message sizes, read/write ratios, and target latency.
2. **Read container limits:** record CPU quota, memory limit, `nofile`, ephemeral ports, and related socket limits.
3. **Set JVM budget:** size heap with headroom for direct memory, native memory, thread stacks, and socket buffers; verify JVM container-CPU detection.
4. **Configure Netty:** choose EventLoop count, bounded executors, appropriate allocator, frame limits, write watermarks, and connection caps.
5. **Load test and overload test:** ramp load in steps while observing throttling, RSS, allocator metrics, FDs, socket states, queue depths, and latency.
6. **Test recovery on load drop and restart:** confirm queues drain, connections close, pooled memory stabilizes, and the app recovers when containers are recreated.
7. **Set alerts:** alert early when CPU throttling, memory usage, FD usage, connection count, or queue depth approaches defined thresholds.

Alert thresholds must reflect headroom and service load characteristics. Do not apply one fixed percentage across all environments. A service maintaining many long-lived connections may need alerts on FD and socket counts; a service handling large messages may need alerts on direct memory and queue depths.

## 8. Common Operational Mistakes

- Setting `-Xmx` equal to the memory limit while ignoring direct buffers, metaspace, thread stacks, and socket buffers.
- Letting Netty choose too many EventLoops relative to CPU quota, producing more threads without improving throughput.
- Running blocking tasks on EventLoops, slowing down many Channels together.
- Increasing `SO_SNDBUF`, `SO_RCVBUF`, or backlog without calculating memory cost across actual socket counts.
- Setting `nofile` lower than needed connections, or checking shell `ulimit` instead of the JVM process.
- Continuously opening/closing outbound connections while ignoring ephemeral port pressure, `TIME_WAIT`, or NAT limits.
- Using unbounded queues so queued data consumes RAM whenever downstream slows down.
- Raising resource limits to mask a buffer leak or Channel lifecycle bug.

## 9. Operational Checklist

- [ ] CPU quota and processor count visible to the JVM have been verified inside the container.
- [ ] EventLoop and executor thread counts match the quota and load-tested workload.
- [ ] Callbacks on EventLoops perform no prolonged blocking work.
- [ ] Memory budget covers heap, direct buffers, Netty allocator, metaspace, stacks, native memory, and socket buffers.
- [ ] `ByteBuf`, frame sizes, and application queues have explicit bounds.
- [ ] JVM `nofile` suffices for sockets and auxiliary descriptors, with headroom.
- [ ] Outbound connection count and creation rate stay within ephemeral port/NAT capacity.
- [ ] Backlog and socket buffers are configured from measurements, not arbitrarily raised.
- [ ] Dashboards or commands exist to inspect CPU throttling, memory events, FDs, socket states, and queue depths.
- [ ] Load testing covered expected limits and verified recovery when load drops or containers restart.

When limits are measured and configured together, Netty can leverage its asynchronous I/O model while staying within predictable resource bounds. CPU quota sets the processing budget, memory limit sets the budget for heap and off-heap regions, and file descriptors plus network limits determine practical connection scale. Stable operations depend on tracking all three groups together in the same load test.
