# BindException and Unavailable Address or Port

When Netty starts a TCP server, calling `ServerBootstrap.bind(...)` asks the operating system to bind a listening socket to a specific IP address and port. If the OS cannot fulfill that request, the bind operation's `ChannelFuture` fails. Common causes include the port already being in use by another process, the IP address not belonging to the current machine, the application lacking permission to bind, or the runtime environment's network configuration not matching the chosen address.

`java.net.BindException` is a subclass of `SocketException`. Its message depends on the OS and may be wrapped in another exception when Netty reports the failure. Therefore, during troubleshooting, inspect the bind address, port, `ChannelFuture` state, and the underlying root exception.

For UDP, Netty also binds a local address, typically via `Bootstrap` and `NioDatagramChannel`. Issues such as an occupied port, non-existent IP, or insufficient permissions can still occur. However, UDP has no TCP `LISTEN` state; when checking the OS, look for UDP sockets rather than filtering only for listening TCP sockets.

## Understanding Bind Errors Correctly

Binding is the step of creating a listening socket on a local address. It takes place before the server accepts connections from clients. A bind error typically appears immediately at startup or when the application creates an additional listener.

| Common message | Possible causes | Direction to check |
|---|---|---|
| `Address already in use` | Another socket already occupies the address and port combination; the application may have initialized the listener twice | Find the process in `LISTEN` state and inspect the server lifecycle |
| `Cannot assign requested address` | The configured IP address is not assigned to any interface in the current network namespace | Check the IP of the machine, container, or pod; verify the bind address |
| `Permission denied` or `Operation not permitted` | The user account running the application lacks permission to bind the port or is restricted by OS policy | Check permissions, capabilities, and network policies |
| `Address family not supported` or similar error | The IPv4/IPv6 address is incompatible with the socket or system configuration | Check the address family and IPv4/IPv6 configuration |

These strings are only diagnostic hints. The same root cause can produce different messages across Windows, Linux, macOS, and various OS versions. Rely on the root exception together with socket state to draw conclusions.

Do not confuse a server bind error with an outbound connection error. `bind()` sets the local address for a socket; `connect()` requests a connection to a remote machine. If the stack trace shows the error originating when a client calls `connect`, inspect network routes, the target address, and source port allocation rather than looking only for a server listener.

## Identifying the Exact Address Netty Is Binding

A socket address consists of an IP address and a port. Two processes normally cannot listen on the same address-and-port combination within the same network namespace, unless the OS and socket configuration permit a specific sharing mode.

The following address forms have distinct meanings:

| Address | Meaning |
|---|---|
| `127.0.0.1` | Listen only on IPv4 loopback; other machines cannot connect directly over a network interface |
| `0.0.0.0` | Listen on all available IPv4 interfaces |
| `::1` | Listen only on IPv6 loopback |
| `::` | IPv6 wildcard address; whether it also accepts IPv4 depends on OS and socket configuration |
| `192.0.2.10` | Listen on that specific IPv4 address; the address must actually be assigned to an appropriate interface |

For example, an application running in a container typically needs to bind to `0.0.0.0` inside the container to receive traffic forwarded from a host port. Binding to `127.0.0.1` inside a container opens the listener only on the container's loopback. Conversely, if the application serves only processes on the same machine, binding to loopback can be an appropriate choice that limits the access surface.

Do not assume `localhost` is always IPv4. This name may resolve to `127.0.0.1`, `::1`, or multiple addresses depending on configuration. If you need a specific interface, configure an IP address verified on the runtime environment. Do not bind to a public IP or another machine's IP if that IP is not assigned to a local interface.

## Reading the Bind Result in Netty

`ServerBootstrap.bind(...)` returns a `ChannelFuture` because binding is asynchronous. On success, the channel has a local address and is ready to accept connections. On failure, `cause()` holds the error to log and handle.

```java
InetSocketAddress bindAddress =
        new InetSocketAddress("0.0.0.0", 8080);

ChannelFuture bindFuture = bootstrap.bind(bindAddress);
bindFuture.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        log.info("Netty server listening at {}",
                future.channel().localAddress());
    } else {
        log.error("Cannot bind Netty server to {}",
                bindAddress, future.cause());
    }
});

// Only wait synchronously on the startup thread, never inside an EventLoop.
bindFuture.sync();
```

In this example, the listener logs the outcome when the operation completes. `sync()` makes the startup thread wait for the bind to finish and throws an exception if the future fails. Do not call `sync()` or a similar blocking wait from the very EventLoop that must process the future; blocking the EventLoop can stall pipeline progress and cause deadlock.

When logging, keep the full exception instead of only logging `getMessage()`. If the startup framework wraps `BindException` in a `ChannelException` or another exception, the stack trace and `cause` chain help identify the root error. Also log the normalized bind address, configured port, runtime environment, and instance name to distinguish multiple listeners.

## Diagnostic Procedure

### 1. Confirm Whether the Port Is Already in Use

First, retrieve the exact port from the process's actual configuration. Then locate sockets in the `LISTEN` state on the machine or network namespace running Netty.

In Windows PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess

Get-Process -Id <PID>
```

For UDP on Windows, use:

```powershell
Get-NetUDPEndpoint -LocalPort 9000 |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

If you need to check with `netstat`, you can run:

```powershell
netstat -ano | findstr :8080
```

On Linux:

```bash
sudo ss -ltnp 'sport = :8080'
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
```

For UDP on Linux:

```bash
sudo ss -lunp 'sport = :9000'
sudo lsof -nP -iUDP:9000
```

These commands help identify the process owning the socket and the address it is listening on. Check both specific addresses and wildcards. A listener on `0.0.0.0:8080` can occupy the port across all IPv4 interfaces, so another listener on `127.0.0.1:8080` typically cannot bind independently in the same namespace either.

If another process is found, determine whether it is an old instance of your own application, a different service, or a process managed by the deployment environment. Terminate a process only after confirming its owner and the impact of doing so; do not kill a process solely based on a PID appearing in the output.

### 2. Check Whether the Application Binds Multiple Times

`Address already in use` can occur even when no external application occupies the port. Common lifecycle bugs include:

- The server startup function is called twice in the same process.
- Multiple beans or modules each create a `ServerBootstrap` and share the same configured port.
- Retry logic creates a new listener while the channel from the previous attempt is still open.
- Tests or hot reloads start a new instance before the old instance closes its listener.
- Multiple replicas run directly in the same network namespace and bind to the same address and port.

Inspect where the startup function is called, where the listening `Channel` is stored, and the shutdown order. A server should have a single clear lifecycle owner. When restarting, close the old channel and wait for its `closeFuture()` or close future to complete before creating a replacement listener.

### 3. Verify the IP Address Exists in the Runtime Environment

If the message is close to `Cannot assign requested address`, compare the configured address with actual interfaces. Check inside the process's exact environment: host machine, container, or pod. An address present on the host is not guaranteed to exist inside a container's network namespace.

On Linux, inspect interfaces with:

```bash
ip address
```

If the application needs to accept connections across multiple IPv4 interfaces, consider binding to `0.0.0.0`. If only a single interface is needed, bind to a verified specific IP. For IPv6, verify whether `::` or a specific address is supported and whether an appropriate dual-stack policy is in place.

In container environments, distinguish the port inside the container from the port published on the host. Two applications in two different containers can use the same internal port, whereas two containers normally cannot publish the same host port on the same host address. Inspect both the application's bind configuration and the runtime's port-mapping configuration.

### 4. Check Port Bind Permissions

On many Unix systems, ports below `1024` are restricted to processes with appropriate privileges, such as administrative privileges or the `CAP_NET_BIND_SERVICE` capability. An application running as a regular user can bind high ports yet fail when binding low ports.

Prefer running applications with the least privilege necessary. A common deployment pattern is to have Netty bind a high port inside a container or application process, and then use a reverse proxy, load balancer, or port forwarding to expose the external port as required. If the environment requires binding a privileged port directly, configure the appropriate capability and verify permissions at runtime rather than running the entire application as root by default.

### 5. Check IPv4, IPv6, and Network Namespace Configuration

A hostname can resolve to an IPv4 or IPv6 address. The socket and runtime environment may not support that address family the way the application expects. Log the resolved numeric address, verify the corresponding interface, and try binding a specific address to isolate the issue.

For an IPv4-only server, use an explicit IPv4 address such as `0.0.0.0` or a verified interface IP. For an IPv6 server, verify the OS allows IPv6 binding and determine whether an IPv6 wildcard socket accepts IPv4. Do not rely on dual-stack assumptions as a default deployment configuration because behavior is system-dependent.

## Choosing Ports and Handling Conflicts Properly

### Use Port `0` When the OS Should Assign a Port Automatically

If the application or test does not require a fixed port, pass port `0` so the OS selects an available ephemeral port. After a successful bind, read the actual port from `Channel.localAddress()`.

```java
ChannelFuture bindFuture = bootstrap
        .bind(new InetSocketAddress("127.0.0.1", 0))
        .sync();

InetSocketAddress actualAddress =
        (InetSocketAddress) bindFuture.channel().localAddress();

int actualPort = actualAddress.getPort();
log.info("Test server is listening on port {}", actualPort);
```

This approach is useful for integration tests and multiple instances running in parallel. Clients or dependent components must obtain the actual port from the channel after binding rather than continuing to use port `0`.

### Do Not Use Reuse Options as a Cure-All

`SO_REUSEADDR` and `SO_REUSEPORT` have semantics that depend on the OS and socket type. `SO_REUSEADDR` can assist in certain restart scenarios, but it does not guarantee allowing two servers to share an active listener. `SO_REUSEPORT` can allow multiple sockets to bind the same address and port on supported OSes, typically for intentional connection distribution designs.

Enable these options only when the architecture requires port sharing behavior and you have verified it on the target OS. They do not replace finding the process holding the socket, closing channels properly, or fixing duplicate initialization bugs. Improper reuse configuration can also distribute traffic unexpectedly.

## Shutting Down the Server in the Proper Order

When the application stops or replaces a listener, close the server channel first and then release the `EventLoopGroup` instances. If restarting immediately on the same port, wait for the close operation to complete before rebinding.

```java
Channel serverChannel = bindFuture.channel();

// When the application receives a shutdown signal:
serverChannel.close().sync();
bossGroup.shutdownGracefully().sync();
workerGroup.shutdownGracefully().sync();
```

The snippet above illustrates the lifecycle order; in real applications, place resource cleanup in `finally` or the framework's lifecycle management mechanism so resources are still released when startup or processing fails. Do not invoke these blocking wait methods from an EventLoop. If a framework already manages an `EventLoopGroup`, let the owning component perform the shutdown and avoid shutting down the group multiple times.

## Handling Examples by Scenario

**Two instances configured on the same port 8080:** determine whether they genuinely need to run on the same host and namespace. If they must run concurrently, assign different ports, bind on separate IPs when the architecture supports it, or place the instances behind a connection coordinator. Do not enable `SO_REUSEPORT` merely to mask a configuration mistake.

**Application works on a dev machine but fails in a container:** check whether the configured IP belongs to the container or only to the host. If it needs to receive traffic published into the container, bind on an appropriate interface inside the container, typically `0.0.0.0`, and verify the host port is not occupied by another process.

**Application fails after an IP configuration change:** check whether the new IP has been assigned to the interface before Netty binds. If the address is assigned dynamically, start the listener only after the network is ready, or bind to a wildcard if deployment policy permits.

**Tests occasionally fail due to port already in use:** avoid hard-coding a shared port across tests running concurrently. Bind to port `0`, read the actual port from the channel, and ensure every test closes the channels and `EventLoopGroup` instances it owns.

## BindException Troubleshooting Checklist

1. Capture the full stack trace and determine whether the failing call is `bind()` or `connect()`.
2. Record the IP, port, and network namespace that Netty is using.
3. Check `LISTEN` sockets and identify the process owning the port.
4. Check whether the application creates duplicate listeners or retries before the old listener closes.
5. Verify the IP belongs to a current interface and matches the IPv4/IPv6 address family.
6. Check the privileges of the user account running the application if binding a restricted port.
7. Consider `SO_REUSEADDR` or `SO_REUSEPORT` only after understanding their semantics on the target OS.
8. After fixing, confirm `ChannelFuture` succeeds and log `channel.localAddress()` to prove the listener bound to the right address.

When troubleshooting concludes, gather concrete evidence: the intended address and port, the process owning the socket prior to the fix, the configuration or lifecycle change made, and the actual channel address after a successful bind. This evidence distinguishes port-in-use errors from address, permission, or network configuration errors and helps reproduce the issue in similar environments.
