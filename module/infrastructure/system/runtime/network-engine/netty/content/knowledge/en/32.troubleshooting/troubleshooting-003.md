# Connection Refused, Connect Timeout, and Network Unreachable

When a Netty client cannot open a TCP connection, three common errors are **Connection refused**, **connect timeout**, and **Network is unreachable**. All three cause **Bootstrap.connect(...)** to fail, yet they describe different points along the packet's path. Proper diagnosis helps determine whether to inspect the server process, listening port, network route, or firewall policy.

In this article, we use a TCP client with **NioSocketChannel** as an example. The principles also apply to other Netty TCP transports; specific exception names may vary depending on the operating system, resolver, and transport in use.

## 1. At Which Stage Does a TCP Connection Fail?

A new TCP connection typically goes through the following steps:

1. The client determines the destination address. If a hostname is used, it must be resolved to an IP address.
2. The OS selects an interface and route to send a SYN packet to the destination IP address and port.
3. The server or a network device along the path processes the SYN.
4. If the server accepts, it replies with SYN-ACK; the client replies with ACK, and the TCP connection is established.
5. Only after TCP connects successfully does the application continue with protocol exchanges, such as the TLS handshake followed by the business protocol.

~~~mermaid
sequenceDiagram
    participant C as Netty client
    participant OS as Network stack / route
    participant S as Server or firewall
    C->>OS: connect(host, port)
    OS->>S: TCP SYN
    alt No valid route
        OS-->>C: Network unreachable
    else Destination rejects connection
        S-->>OS: TCP RST or reject
        OS-->>C: Connection refused
    else No timely response received
        Note over OS,S: SYN or response dropped / lost
        OS-->>C: Connect timeout
    else Server accepts
        S-->>OS: SYN-ACK
        OS->>S: ACK
        OS-->>C: TCP connected
        C->>S: TLS handshake / application data
    end
~~~

The diagram illustrates the common distinction. In practice, a firewall can actively reject or silently drop packets; network devices can also return ICMP unreachable. Therefore, combine the exception, failure duration, and checks from the exact environment running the client instead of relying on a single log line.

## 2. Distinguishing the Three Errors

| Symptom | Network-layer meaning | Common exceptions | Common causes |
|---|---|---|---|
| **Connection refused** | The destination address is reachable, but connecting to the port is rejected; TCP usually receives an RST or a firewall actively rejects | `java.net.ConnectException` with a message containing `Connection refused`; Netty may wrap the exception in another exception | No process listening on that port, wrong port, server bound only to loopback/another interface, service not ready yet, firewall reject |
| **connect timeout** | The client sent a connection request but did not receive a handshake result before the wait deadline | `io.netty.channel.ConnectTimeoutException` or a timeout exception from the transport/OS | Firewall or network policy dropping packets, asymmetric/one-way route, unresponsive destination IP, overloaded server, SYN backlog, or configured timeout too short |
| **Network is unreachable** | The network stack cannot find a valid path or receives a network unreachable notification | `java.net.NoRouteToHostException` or an equivalent network error message | Missing route, interface/VPN down, wrong subnet, policy routing, container network configuration, or IPv4/IPv6 mismatch |

### 2.1. Connection refused

This error usually appears quickly. The client attempted to open a connection to an address and port, and the remote peer or an intermediary device rejected it. The classic case is that the server is not running or not listening on the port the client is calling.

For example, the server listens only on **127.0.0.1:9000**, while the client connects to LAN IP **192.168.1.20:9000**. Connecting via loopback on the server itself succeeds, but other machines cannot connect to a socket bound only to loopback. Similarly, the server might listen on port **9001** while the client is configured for **9000**.

Inspect the server process, bind address, and actual port. If running in a container, check both the port inside the container and the port publishing or service mapping at the host/orchestrator level. A port opened inside a container does not automatically mean it is exposed to the external network.

Connection refused can also be active behavior from a firewall or proxy. Thus, if you are certain the server is listening on the right address and port, check reject rules on the host, security groups, network policies, and intermediary devices.

### 2.2. connect timeout

A timeout typically means the client did not receive a response completing the TCP handshake within the allowed time. A firewall silently dropping SYN, an asymmetric route, or an unresponsive server can produce this symptom. A timeout configured too short relative to network latency can also cause valid connections to fail.

A timeout does not prove the server received the SYN. The packet may have been blocked before reaching the server. Conversely, the server may have received the SYN while the SYN-ACK was blocked on the return path. Therefore, compare client, server, and firewall logs whenever possible.

In Netty, **ChannelOption.CONNECT_TIMEOUT_MILLIS** bounds the waiting time for connection establishment. It is not a deadline for a request after TCP has connected. If the connection succeeds but the application receives no response, inspect protocol-level timeouts, request deadlines, or **ReadTimeoutHandler** depending on your design.

### 2.3. Network is unreachable

This error points attention to routing and network configuration on the machine running the client. For example, a container lacks a default route, a VPN has not installed routes to an internal network, an interface is down, or the destination subnet is not covered by any valid route.

If a hostname resolves to both IPv4 and IPv6, verify which address the client is actually connecting to. A missing IPv6 route can cause a connection attempt to fail even though the IPv4 path works, or vice versa. Check DNS, the selected address, and the corresponding route before concluding the server is down.

**No route to host** and **Network is unreachable** messages may map differently across operating systems. Keep the original exception and OS message in logs for diagnosis.

## 3. Ruling Out Errors at Other Stages

Not every error occurring around `connect` belongs to the three groups above:

- **UnknownHostException** usually indicates the hostname cannot be resolved. Check DNS, service names, search domains, and the resolver of the client's runtime environment.
- **UnresolvedAddressException** can appear when an address has not been resolved before the transport uses it. Check how `SocketAddress` is constructed and Netty's resolver.
- **TLS handshake** errors occur after TCP has connected. With Netty, inspect **SslHandler.handshakeFuture()** and certificates, hostname verification, trust store, protocol, or cipher suites.
- **ReadTimeoutException** typically relates to not receiving data within a specified period after the channel is already active. It differs from a TCP connect timeout.
- Connection close or reset errors after a successful connection should be diagnosed in the data transfer phase, such as server restart, peer closing the socket, idle timeout, or protocol error.

Distinguishing the phases prevents changing **CONNECT_TIMEOUT_MILLIS** to fix a TLS or request timeout error unrelated to TCP connect.

## 4. Outside-In Diagnostic Procedure

Perform checks from the exact machine, container, pod, or network namespace running the Netty client. A test succeeding on a developer's laptop does not prove a production container has the same DNS, routes, or firewall policies.

### Step 1: Confirm the Endpoint

Record the hostname, port, scheme/protocol, resolved IP address, and active environment configuration. Check environment variables, configuration files, service discovery, and profile-specific settings to rule out the application using an outdated endpoint.

If the hostname returns multiple addresses, test each appropriate address and note which ones succeed. Do not replace a hostname with a hard-coded IP as a permanent fix if the system relies on DNS or service discovery.

### Step 2: Check That the Server Listens on the Right Address and Port

On Linux, you can run:

~~~bash
ss -lntp
ss -lntp 'sport = :9000'
~~~

On Windows, use PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 9000
~~~

Compare the local address with the address the client accesses. **127.0.0.1** or **::1** serves only the respective loopback; **0.0.0.0** and **::** generally indicate binding across corresponding interfaces, though IPv4/IPv6 behavior also depends on OS configuration. Verify port mapping if the server runs in a container.

### Step 3: Probe TCP from the Exact Client Environment

On Linux or environments with netcat:

~~~bash
nc -vz -w 3 example.internal 9000
~~~

On Windows:

~~~powershell
Test-NetConnection -ComputerName example.internal -Port 9000 -InformationLevel Detailed
~~~

These commands test the ability to open a TCP connection independently of the application's data-processing pipeline. If the command also fails, focus on DNS, routes, firewalls, port mapping, and the listener. If the command succeeds while Netty fails, compare the resolved hostname/IP, proxy or resolver, timing of the test, network namespace, and the application's transport configuration.

**ping** only checks ICMP echo if the network allows it. Many systems block ICMP while still permitting TCP, so a failed ping is not sufficient to conclude a TCP port is unreachable.

### Step 4: Inspect Routes and Interfaces

On Linux:

~~~bash
ip addr
ip route
ip route get 192.0.2.10
~~~

Replace **192.0.2.10** with the actual target IP address. **ip route get** shows which route/interface the kernel expects to use to reach that address. On Windows, use **ipconfig /all** and **route print** to view interfaces, gateways, and the routing table.

If a route is missing or selects the wrong interface, fix network configuration, VPN, subnet, or the route table. If the route looks right yet connections time out, continue inspecting the bidirectional path and packet filtering policies.

### Step 5: Check Firewalls, Security Groups, and NAT

Inspect inbound rules on the server, outbound rules on the client, firewalls between networks, security groups, network ACLs, Kubernetes NetworkPolicies, and port forwarding. Determine whether rules **REJECT** or **DROP**: reject typically produces a fast refusal, whereas drop makes the client wait until timeout.

With NAT or container networking, verify the translated address/port and the return path. A rule allowing SYN to reach the server while blocking SYN-ACK on the way back can still cause a timeout.

### Step 6: Correlate Server Logs and Load

Check when the server started, when it began listening, connection counts, backlog, file descriptor limits, and system resources. If errors appear only under increased load, consider whether the server or a network device cannot process new connections fast enough. Align timestamps between client and server to avoid misinterpreting logs from different times.

| Check result | Next action |
|---|---|
| No listener on target port | Start the right service, fix the port or bind configuration; check readiness before the client connects |
| Listener bound only to loopback | Bind to an interface matching the access scope and check firewall rules |
| TCP probe refused | Verify listener, port mapping, and reject rules |
| TCP probe timed out | Check bidirectional routes, firewall drops, security groups, NAT, and server responsiveness |
| Route lookup finds no path | Fix routes, interfaces, VPN, or container/pod network configuration |
| TCP probe succeeds but Netty fails | Compare resolved endpoint, transport/resolver, connection timing, and actual application config |

## 5. Observing Connection Errors in Netty

**Bootstrap.connect(...)** returns a **ChannelFuture**. Attach a listener to handle the result asynchronously and log both the endpoint and the root exception:

~~~java
EventLoopGroup group = new NioEventLoopGroup();

Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            channel.pipeline().addLast(new MyClientHandler());
        }
    });

ChannelFuture connectFuture = bootstrap.connect("example.internal", 9000);
connectFuture.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        Channel channel = future.channel();
        log.info("TCP connected: remote={}, local={}",
            channel.remoteAddress(), channel.localAddress());
    } else {
        log.warn("TCP connect failed: remote=example.internal:9000",
            future.cause());
    }
});
~~~

**MyClientHandler** represents the application's handler. In real code, obtain the hostname and port from validated configuration and log them alongside a correlation ID or service name to cross-reference logs. Do not log only **connect failed** while discarding **future.cause()**: the root exception usually contains the error type and OS message needed to distinguish refused, timeout, and unreachable.

Useful exception types when reading logs:

- Netty's **ConnectTimeoutException** typically indicates a timeout triggered by Netty's connect timeout mechanism.
- Java's **ConnectException** typically appears when a connection is refused, though you must read both the message and cause because exceptions can be wrapped.
- **NoRouteToHostException** typically points to a routing error or an unreachable notification from the network stack.

Class names and messages are not a uniform contract across all platforms. Do not build classification logic solely by string-matching **refused** or **unreachable** and discarding the cause. Log the full exception, endpoint, attempt duration, and runtime environment; you can add classification for metrics after verifying across supported transports and OSes.

### 5.1. Setting Connect Timeout for Its Intended Purpose

**CONNECT_TIMEOUT_MILLIS** sets a limit for the TCP establishment phase. The value **3_000** in the example merely illustrates one configuration; systems must choose values based on network latency, deployment topology, latency requirements, and overall request deadlines.

Lowering the timeout helps the application detect unresponsive connections earlier, but can also increase false errors on slow networks. Raising the timeout only makes the client wait longer; it does not fix wrong routes or firewalls dropping packets. Do not use **SO_KEEPALIVE** as a substitute for connect timeout: keepalive detects an unresponsive peer on an already established connection.

### 5.2. Keeping the EventLoop Unblocked

Do not call **connectFuture.sync()**, **await()**, or **Thread.sleep()** inside handlers or callbacks running on the EventLoop. Blocking the EventLoop can slow down other channels on the same EventLoop, causing timeout symptoms to cascade.

Use listeners as shown in the example to handle results. If synchronous waiting is needed during initialization, perform it only on an orchestration thread outside the EventLoop and consider its impact on startup time. Do not move a blocking wait into a handler just to write sequential control flow.

## 6. Remediation and Recovery by Error Type

### When Encountering Connection refused

1. Confirm the service has started and bound to the right address and port.
2. Check server readiness; avoid letting clients connect before the server starts listening.
3. Inspect port mappings, service discovery, and firewall reject rules.
4. If the server starts slowly, use bounded retries with backoff to wait for service readiness.

### When Encountering connect timeout

1. Check bidirectional routes, firewall drops, security groups, and NAT.
2. Compare the timeout duration against normal latency and the request deadline.
3. Check server load, backlog, and capacity to process new connections.
4. Retry only when errors are likely transient; limit retry attempts and use exponential backoff with jitter to avoid multiple clients creating synchronized load spikes.

### When Encountering Network is unreachable

1. Verify interfaces, gateways, VPN, and route tables in the exact network namespace.
2. Check routes to every IP address returned by DNS, including both IPv4 and IPv6 if used.
3. Fix the network configuration or policy routing before enabling retries.

Retries cannot create a missing route. A continuous connect loop in that case only generates unnecessary logs and load. Across all three error types, retry automatically only when the application's recovery policy permits; bound the attempt count, total duration, and retry rate. For non-idempotent business operations, do not assume a request can be resent simply because the previous connection attempt failed.

If the client uses long-lived connections, schedule reconnects using an appropriate application scheduler or **EventLoop.schedule(...)** with backoff and jitter. Never sleep on the EventLoop. When shutting down the application, close active channels and call **shutdownGracefully()** on **EventLoopGroup** according to the application's resource management lifecycle.

## 7. Production Troubleshooting Checklist

- [ ] Record hostname, port, resolved IP, timestamp, and client runtime environment.
- [ ] Preserve the full exception from **ChannelFuture.cause()** and determine whether the error occurred before or after the TCP handshake.
- [ ] Verify the server listens on the right address/port and that containers publish required ports.
- [ ] Probe TCP from the same machine or network namespace as the Netty client.
- [ ] Inspect routes, interfaces, VPN, firewalls, security groups, NAT, and network policies.
- [ ] Correlate client/server logs and check load if errors happen in bursts.
- [ ] Review **CONNECT_TIMEOUT_MILLIS**, retry policy, and overall deadlines.
- [ ] Ensure callbacks do not block the EventLoop and resources are closed following their lifecycle.

## 8. Practice Scenario

A Netty client inside a container calls **api.internal:9000**. After deploying a new version, the client immediately reports **Connection refused**. Testing from the host machine shows **localhost:9000** works, whereas testing from inside the container fails.

Verify in order the address DNS returns inside the container, the address the server binds to, the service port in the container, and the port mapping. If the server binds only to **127.0.0.1**, connections from other containers or machines will not reach that socket. If the service in the container listens on **9000** while the service mapping mistakenly points to **9001**, the client will likewise fail to reach the right port. After fixing the bind or mapping, test TCP from the container itself before retesting Netty.

In another scenario, the same endpoint initially works but occasionally times out. Record the IP selected on each attempt, connect duration, routes, and firewall status. If only an IPv6 address times out while IPv4 succeeds, investigate IPv6 routing or the corresponding listener configuration. If all addresses time out during peak load, check backlog, server resources, and network devices. Increasing the timeout may alter how often errors are observed, but only data from these verification steps reveals the root cause.

When reading Netty logs, always answer three questions: which endpoint is the client connecting to, how long did the TCP operation take to fail, and what is the root exception? Combining these three facts with a TCP probe from the exact runtime environment quickly narrows the scope between listener, routing, and network policy.
