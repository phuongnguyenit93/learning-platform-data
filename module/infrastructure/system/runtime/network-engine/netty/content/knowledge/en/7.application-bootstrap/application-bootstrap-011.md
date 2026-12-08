# Organizing Bootstrap Configuration by Environment

A Netty server can run the **same application code** across development (dev), staging, and production, yet startup values like bind address, port, TLS, worker `EventLoop` count, frame limits, and timeouts typically differ. If these values are hardcoded or mixed into business logic, applications risk binding the wrong port, exposing unintended endpoints, accidentally disabling TLS, or lacking resource bounds in deployment.

In the **Application Bootstrap** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module, the goal is to structure bootstrap configuration into a clear **load → validate → allocate resources → bind → signal readiness → shutdown** flow while keeping strict boundaries between Netty's mechanics and application policies. This lesson uses an asynchronous TCP server as its example; the same principles apply to Netty clients, UDP, and other transports.

## 1. Why Organize Configuration by Environment?

Imagine a server receiving device commands:

- **Dev:** runs on a laptop, binds only `127.0.0.1` for easy debugging; TLS may be disabled during local testing.
- **Staging:** runs in an integration environment with TLS enabled and payload limits/timeouts close to production; uses staging certificates and downstream services.
- **Production:** enforces controlled endpoints, policy-compliant TLS and authentication, strict connection/frame/queue limits, and full observability.

If you manually edit Java lines like `.channel(...)`, `.childOption(...)`, or `SslHandler` at each deploy, two environments may run **divergent source code**. A far better approach is building one identical artifact, supplying environment-specific configuration, and validating it before the server accepts connections.

**Distinction to keep:** "environment-specific config" does not mean dev skips all validation. Dev can use local endpoints and test credentials, yet frame decoders, message rules, and input validation must stay consistent with the protocol contract.

## 2. Categorizing Configuration Before Deployment

| Category | Examples | Impact |
| --- | --- | --- |
| Environment identity | `NETTY_PROFILE=dev/stage/prod` | Picks sensible defaults and security constraints |
| Listen address | `NETTY_BIND_HOST`, `NETTY_PORT` | Where the server listens—loopback only vs. network interface |
| Transport & concurrency | NIO/epoll/kqueue, boss/worker threads | How EventLoops manage connections; depends on platform and load |
| Parent socket | `SO_BACKLOG` | Tunes the listening channel's pending-accept queue |
| Child socket | `TCP_NODELAY`, `SO_KEEPALIVE` | Behavior on accepted TCP connections |
| Protocol & memory | Max payload/frame, codecs, charset | Protects against oversized payloads and enforces message framing |
| Flow control | `WriteBufferWaterMark`, in-flight quotas, `AUTO_READ` | Bounds queued data and reacts to slow peers |
| Timeouts | Read idle, TLS handshake, business deadlines | Prevents unbounded resource retention and defines expiry actions |
| TLS & identity | TLS enabled, cert/key, trust, mTLS | Secures the channel and defines peer verification |
| Observability & ops | Log levels, metric labels, readiness, shutdown timeout | Ensures stable operations and diagnosability |

Three core principles:

1. **Separate values from mechanics.** `ServerBootstrap` consumes preloaded and validated settings; it should not scatter reads across dozens of environment variables itself.
2. **Consistency across environments.** Good staging configs test the same protocol rules and resource bounds as production, barring explicitly documented differences.
3. **Never embed secrets in code.** Private keys, key passwords, tokens, and service credentials should arrive via proper secret-management mechanisms, typically mounted files/keystores or restricted secret stores.

### Suggested Matrix Across Dev, Staging, and Production

| Property | Dev | Staging | Production |
| --- | --- | --- | --- |
| Bind host | `127.0.0.1` | Internal interface or behind ingress | Interface permitted by network and firewall |
| TCP port | `9000` | `9443` | `8443` (example; may vary) |
| TLS in Netty | Optional for local testing | Mandatory per example policy | Mandatory per example policy |
| Certificates | Dev cert if TLS enabled | Staging secret | Secret issued by key/cert management |
| Worker threads | Small for easy observation | Near production sizing | Tuned to CPU and load benchmarks |
| Max frame | Matches protocol contract | Matches production | Matches staging, strictly bounded |
| Read idle timeout | Relaxed enough for debugging | Near production | Tuned to protocol and heartbeat |
| Backpressure | Watermarks and queue limits active | Tested against slow peers | Monitored and tuned under real load |
| Logging | Detailed while avoiding secrets | Sufficient for error investigation | Structured logs/metrics/tracing with sensitive-data filtering |

These port and thread numbers are **design examples**, not Netty requirements. What matters is declaring profiles explicitly, assigning configuration owners, and rolling changes through controlled deployment processes. If an organization terminates TLS at a trusted ingress/proxy rather than inside the app, design the trust boundary and internal configuration explicitly; the Java example here **deliberately enforces TLS inside Netty for staging/production**.

## 3. Configuration Sources and Precedence Order

A clean, container-friendly approach is reading from **process environment variables**:

~~~text
                        Deployment / Process
                  (dev, staging, or production)
                                 │
                   Environment variables
                                 │
                                 ▼
                    ServerSettings.load()
                    - parse types
                    - cross-validate constraints
                    - fail fast if invalid
                                 │
                                 ▼
                        Validated settings
                                 │
                 ┌───────────────┴───────────────┐
                 ▼                               ▼
          SslContext (if on)           EventLoopGroups
                 │                               │
                 └───────────────┬───────────────┘
                                 ▼
                     ServerBootstrap + pipeline
                                 │
                             bind()
                                 │
                   ChannelFuture succeeds
                                 │
                 Ready at listening socket level
~~~

Many configuration systems exist: YAML/JSON files, JVM system properties, environment variables, config services, or secret managers. You do not have to pick a single one, yet **precedence order must be fixed and documented**, for instance: safe defaults → profile config → deployment config → platform-injected secrets. Never let two config sources silently override each other by accident.

In the example below, we pick a minimal, reproducible policy: **conditional profile defaults overridden by environment variables**. It does not auto-read `.env` files; local runs needing `.env` should have the launcher populate process environment variables beforehand. Once the JVM is running, editing external config files will not automatically reconfigure `ServerBootstrap`; hot reloading requires explicit design.

### Concrete Set of Configuration Variables

| Variable | Role | Example Dev Default |
| --- | --- | --- |
| `NETTY_PROFILE` | `dev`, `stage`, or `prod` | `dev` |
| `NETTY_BIND_HOST` | Listening address/interface | `127.0.0.1` |
| `NETTY_PORT` | TCP port | `9000` |
| `NETTY_TLS_ENABLED` | Enable/disable TLS | `false` in dev; `true` in stage/prod |
| `NETTY_TLS_CERT_FILE` | Path to PEM certificate chain | Empty if TLS disabled |
| `NETTY_TLS_KEY_FILE` | Path to PEM private key | Empty if TLS disabled |
| `NETTY_BOSS_THREADS` | EventLoops handling accept | `1` |
| `NETTY_WORKER_THREADS` | Worker EventLoops | Small value capped by CPU |
| `NETTY_BACKLOG` | Parent channel `SO_BACKLOG` | `256` |
| `NETTY_MAX_PAYLOAD_BYTES` | Max byte size per payload frame | `65536` |
| `NETTY_READ_IDLE_SECONDS` | Limit without inbound application data | `60` |
| `NETTY_WRITE_LOW_BYTES` | Pending outbound low watermark | `32768` |
| `NETTY_WRITE_HIGH_BYTES` | High watermark | `65536` |

**Example constraints:** stage/prod must explicitly set `NETTY_BIND_HOST` and `NETTY_PORT`; TLS cannot be disabled; cert/key paths must exist and be readable; port must fall in 1–65535; frame size and thread counts must be valid; low watermark must be strictly less than high watermark. Validate these **before binding** so misconfigurations do not turn into runtime failures only after clients arrive.

## 4. Loading Configuration into Immutable Types and Failing Fast

Rather than calling `System.getenv("...")` directly inside every `ChannelInitializer`, load configuration **once** at startup, parse numeric/boolean/enum types, validate all cross-field constraints, and pass an immutable object into Netty initialization.

Example using **Java 17+** (`record`) and Netty 4.x. `Settings.from(Map<String,String>)` can be unit-tested with synthetic maps; `System.getenv()` is called solely at the application entry point.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Map;

public final class NettySettings {
    public enum Profile { DEV, STAGE, PROD }

    public record Settings(
            Profile profile,
            String bindHost,
            int port,
            boolean tlsEnabled,
            Path certFile,
            Path keyFile,
            int bossThreads,
            int workerThreads,
            int backlog,
            int maxPayloadBytes,
            int readIdleSeconds,
            int writeLowBytes,
            int writeHighBytes) {

        public static Settings from(Map<String, String> vars) {
            Profile profile = Profile.valueOf(
                    value(vars, "NETTY_PROFILE", "dev")
                            .toUpperCase(Locale.ROOT));

            // Never silently bind publicly in stage/prod.
            String host = value(vars, "NETTY_BIND_HOST",
                    profile == Profile.DEV ? "127.0.0.1" : "");
            String portText = value(vars, "NETTY_PORT",
                    profile == Profile.DEV ? "9000" : "");

            int port = parseInt("NETTY_PORT", portText);
            boolean tls = parseBoolean(vars, "NETTY_TLS_ENABLED",
                    profile != Profile.DEV);

            int bosses = intValue(vars, "NETTY_BOSS_THREADS", 1);
            int workers = intValue(vars, "NETTY_WORKER_THREADS",
                    Math.max(2, Math.min(8,
                            Runtime.getRuntime().availableProcessors())));
            int backlog = intValue(vars, "NETTY_BACKLOG", 256);
            int maxPayload = intValue(vars, "NETTY_MAX_PAYLOAD_BYTES",
                    64 * 1024);
            int readIdle = intValue(vars, "NETTY_READ_IDLE_SECONDS", 60);
            int low = intValue(vars, "NETTY_WRITE_LOW_BYTES", 32 * 1024);
            int high = intValue(vars, "NETTY_WRITE_HIGH_BYTES", 64 * 1024);

            if (host.isBlank() || port < 1 || port > 65535) {
                throw new IllegalArgumentException(
                        "Invalid NETTY_BIND_HOST/NETTY_PORT");
            }
            if (bosses < 1 || workers < 1 || backlog < 1
                    || maxPayload < 1 || maxPayload > 16 * 1024 * 1024
                    || readIdle < 1 || low < 0 || high <= low) {
                throw new IllegalArgumentException(
                        "Invalid thread, frame, idle, or watermark settings");
            }
            if (profile != Profile.DEV && !tls) {
                throw new IllegalArgumentException(
                        "STAGE/PROD require TLS enabled under example policy");
            }

            Path cert = null;
            Path key = null;
            if (tls) {
                String certName = value(vars, "NETTY_TLS_CERT_FILE", "");
                String keyName = value(vars, "NETTY_TLS_KEY_FILE", "");

                if (certName.isBlank() || keyName.isBlank()) {
                    throw new IllegalArgumentException(
                            "Enabling TLS requires both PEM cert and key");
                }
                cert = Path.of(certName);
                key = Path.of(keyName);
                if (!Files.isRegularFile(cert) || !Files.isReadable(cert)
                        || !Files.isRegularFile(key)
                        || !Files.isReadable(key)) {
                    throw new IllegalArgumentException(
                            "TLS file does not exist or is not readable");
                }
            }

            return new Settings(profile, host, port, tls, cert, key,
                    bosses, workers, backlog, maxPayload, readIdle,
                    low, high);
        }

        private static String value(Map<String, String> vars,
                String key, String fallback) {
            String value = vars.get(key);
            return value == null ? fallback : value.trim();
        }

        private static int intValue(Map<String, String> vars,
                String key, int fallback) {
            return parseInt(key, value(vars, key,
                    Integer.toString(fallback)));
        }

        private static int parseInt(String key, String text) {
            try {
                return Integer.parseInt(text);
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException(
                        key + " must be an integer", e);
            }
        }

        private static boolean parseBoolean(Map<String, String> vars,
                String key, boolean fallback) {
            String raw = value(vars, key,
                    Boolean.toString(fallback)).toLowerCase(Locale.ROOT);
            return switch (raw) {
                case "true" -> true;
                case "false" -> false;
                default -> throw new IllegalArgumentException(
                        key + " must be true or false");
            };
        }
    }
}
~~~

**Why design it this way?** Immutable settings eliminate the risk of one connection reading limit A while another reads limit B due to mutable globals changing mid-startup. Errors like `NETTY_PORT=abc`, `NETTY_WRITE_LOW_BYTES` exceeding the high threshold, or disabling TLS in stage throw immediately before the server reports ready.

Checking file existence/readability alone does not prove the certificate matches the private key or the chain is trusted; the subsequent `SslContext` creation validates format and usability further. For encrypted private keys, keystores, or secret managers, use appropriate key-loading APIs; this template assumes readable PEM files and **never logs secret contents**.

## 5. Applying Settings to `ServerBootstrap` and the Child Pipeline

Once `Settings.from(System.getenv())` succeeds, the application can construct a Netty setup aligned with validated config. The example below uses `NioEventLoopGroup` and `NioServerSocketChannel` with a **4-byte big-endian length-prefix + UTF-8 payload** TCP protocol. The server receives `PING` and replies `PONG`. This protocol demo keeps focus on bootstrap; production requires auth, authorization, structured logging, and in-flight request limits.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class ConfigurableNettyServer {
    public static void main(String[] args) throws Exception {
        // Fail fast before opening sockets or reporting ready.
        NettySettings.Settings cfg =
                NettySettings.Settings.from(System.getenv());

        // Shared SslContext; each child creates its own SslHandler.
        SslContext tlsContext = cfg.tlsEnabled()
                ? SslContextBuilder.forServer(
                        cfg.certFile().toFile(),
                        cfg.keyFile().toFile()).build()
                : null;

        EventLoopGroup bosses = new NioEventLoopGroup(cfg.bossThreads());
        EventLoopGroup workers = new NioEventLoopGroup(cfg.workerThreads());

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bosses, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, cfg.backlog())
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                        new WriteBufferWaterMark(
                                cfg.writeLowBytes(), cfg.writeHighBytes()))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        configurePipeline(ch.pipeline(), cfg, tlsContext);
                    }
                });

            Channel listening = bootstrap.bind(
                    new InetSocketAddress(cfg.bindHost(), cfg.port()))
                    .sync() // Block only the main thread.
                    .channel();

            // Never print private keys, tokens, or secrets to logs.
            System.out.printf("profile=%s host=%s port=%d tls=%b%n",
                    cfg.profile(), cfg.bindHost(), cfg.port(),
                    cfg.tlsEnabled());

            // Demo waits until the listening Channel closes.
            listening.closeFuture().sync();
        } finally {
            bosses.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    static void configurePipeline(ChannelPipeline p,
            NettySettings.Settings cfg, SslContext tlsContext) {
        if (tlsContext != null) {
            p.addLast("tls",
                    tlsContext.newHandler(p.channel().alloc()));
        }

        // Tracks idle based on application data post-SslHandler if TLS is on.
        p.addLast("readIdle", new IdleStateHandler(
                cfg.readIdleSeconds(), 0, 0));

        // Frame = 4-byte length + payload (excluding the 4-byte header).
        p.addLast("frameDecoder", new LengthFieldBasedFrameDecoder(
                cfg.maxPayloadBytes() + 4, 0, 4, 0, 4));

        // Outbound: CommandHandler writes a payload ByteBuf.
        p.addLast("frameEncoder", new LengthFieldPrepender(4));
        p.addLast("command", new CommandHandler());
    }

    static final class CommandHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf payload) {
            // Frame decoder has already enforced length bounds.
            String command = payload.toString(StandardCharsets.UTF_8);
            String response = "PING".equals(command)
                    ? "PONG" : "ERR:UNKNOWN_COMMAND";

            ctx.writeAndFlush(
                    Unpooled.copiedBuffer(
                            response, StandardCharsets.UTF_8))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // SimpleChannelInboundHandler auto-releases payload by default.
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event) throws Exception {
            if (event instanceof IdleStateEvent idle
                    && idle.state() == IdleState.READER_IDLE) {
                ctx.close();
                return;
            }
            super.userEventTriggered(ctx, event);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Real code needs contextual logging; handle decode/TLS errors separately.
            ctx.close();
        }
    }
}
~~~

Because `CommandHandler` calls `ctx.writeAndFlush(ByteBuf)`, outbound starts at that handler and flows backward through `LengthFieldPrepender`, then `SslHandler` if present. Clients must speak the **exact same wire protocol**; one TCP `write` is not one message. `LengthFieldBasedFrameDecoder` emits payloads only when all bytes arrive, while rejecting frames exceeding `maxFrameLength`.

Regarding `ByteBuf` lifecycle, `SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound payloads after `channelRead0()`. Newly allocated buffers handed to `writeAndFlush()` are managed by the outbound chain; the application must not release them again right after sending. To keep data for async tasks, define clear ownership and balance `retain()/release()`.

Note that `IdleStateHandler` here closes connections after a period with **no inbound data**. That is an illustrative policy, unsuitable for all protocols: clients might send heartbeats less frequently or perform long processing between requests. In production, tune timeouts/heartbeats/closure to protocol contracts and observed metrics.

## 6. Why Each Configuration Value Maps to a Specific Level

| Value | Where Used in Example | Rationale |
| --- | --- | --- |
| `bossThreads` | Boss `new NioEventLoopGroup(...)` | Handles listening/accept, not one thread per client |
| `workerThreads` | Worker `NioEventLoopGroup` | I/O for many children; handlers stay short and non-blocking |
| `backlog` | `option(SO_BACKLOG, ...)` | Belongs to the listening/parent channel |
| `writeLowBytes / writeHighBytes` | `childOption(WRITE_BUFFER_WATER_MARK, ...)` | Applies to each accepted TCP connection |
| `maxPayloadBytes` | Creates `LengthFieldBasedFrameDecoder` in `childHandler` | Each child needs its own decoder and framing state |
| `readIdleSeconds` | Per-child `IdleStateHandler` | Monitors inbound activity per connection |
| `tlsContext` | One shared `SslContext`; one `SslHandler` per child | TLS handshake/session state is per-connection |
| `bindHost / port` | `bootstrap.bind(...)` | Listening socket address |
| Profile and policies | `Settings.from(...)` before bootstrap | Fail fast; prevent opening ports with invalid settings |

**`option(...)` and `childOption(...)` are not interchangeable.** `SO_BACKLOG` belongs to the listening socket, whereas `TCP_NODELAY`, `SO_KEEPALIVE`, and write-buffer watermarks belong to accepted sockets.

**`handler(...)` and `childHandler(...)` differ too:** `handler(...)` attaches to the parent channel, typically for observing accept lifecycle; `childHandler(...)` initializes pipelines for each client. Putting per-connection decoders on the parent will never decode application payloads from children.

## 7. Separating Transport Config from Business Policies

A maintainable structure as applications grow:

~~~text
Config source
  └── Environment/Profile + Secrets
           │
           ▼
      ServerSettings  (validated, immutable)
           │
           ├── TLS configuration
           ├── Netty transport settings
           ├── Protocol limits
           └── App runtime policies
                    │
                    ▼
               ServerFactory
                    │
          ┌─────────┴──────────┐
          ▼                    ▼
      Bootstrap            PipelineFactory
          │                    │
      Listening           Each child Channel
          │                    │
          └──────────┬─────────┘
                     ▼
                 Business service
~~~

In production codebases, `Settings` can split into records like `TransportSettings`, `TlsSettings`, `ProtocolSettings`, and `BusinessLimits`. However, split classes only when it clarifies validation; avoid over-abstracting small services.

Items needing dedicated **policy** management:

- **EventLoop:** thread count alone will not fix synchronous database calls. Handlers must avoid blocking; offload heavy tasks to bounded executors or use async APIs.
- **Backpressure:** `WriteBufferWaterMark` only exposes `Channel.isWritable()` and `channelWritabilityChanged()`. Applications must throttle producers, bound in-flight queues, and resume cleanly when writable returns.
- **Authentication/authorization:** enabling TLS does not equate to authenticating accounts or authorizing commands. With mTLS, configure trust managers and map certificate identities to application permissions.
- **Timeouts:** distinguish **client** connect timeout (`CONNECT_TIMEOUT_MILLIS`), server child read idle, TLS handshake timeout, and business deadlines. Do not treat client connect timeout as an accept limit on `ServerBootstrap`.
- **Protocol:** payload/encoding/version limits must stay compatible between client and server; never vary wire formats arbitrarily per profile.
- **Retries:** Netty has no built-in idempotency awareness. Server restarts or client reconnects can cause duplicate requests; applications must define deduplication policies.

## 8. Securing Configuration for Staging/Production

Startup errors often surface only when promoting across environments:

1. **Wrong key/certificate path:** `SslContext` construction fails or client TLS handshakes fail. Validate files and monitor handshake failures without logging private keys.
2. **Unintended `0.0.0.0` binding:** binds all matching IPv4 interfaces. Enforce ingress, firewalls, and authentication—never rely solely on TLS presence.
3. **Dev certs in production:** manage issuance, rotation, revocation, and trust stores strictly per environment.
4. **Leaking secrets into repos or startup logs:** environment variables may be visible via debug tools or process inspection depending on platform; use mounted secret files, keystores, and strict file permissions when supported.
5. **Disabling TLS for debugging:** prevent production profiles from silently downgrading security. `Settings` explicitly rejects `NETTY_TLS_ENABLED=false` in `STAGE/PROD`.
6. **Assuming TLS is finished after bind:** `bind()` succeeding only proves the listening channel opened; TLS handshakes run **per child connection** and can fail individually.

When certificates/keys rotate on disk, an already-created `SslContext` does not reload automatically in this example. Build a **safe context-reload workflow or instance rolling restart** accounting for active connections. Never mutate TLS state haphazardly across concurrent EventLoop callbacks.

## 9. Testing Configuration and Pipelines Independently

Once configuration loads into immutable types, many failure modes can be tested **without opening a TCP port**.

### 9.1. Testing Profile Fail-Fast Rules

~~~java
import org.junit.jupiter.api.Test;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

class NettySettingsTest {

    @Test
    void devMacDinhChiBindLoopback() {
        NettySettings.Settings cfg =
                NettySettings.Settings.from(Map.of("NETTY_PROFILE", "dev"));

        assertEquals("127.0.0.1", cfg.bindHost());
        assertEquals(9000, cfg.port());
        assertFalse(cfg.tlsEnabled());
    }

    @Test
    void productionKhongDuocTatTls() {
        Map<String, String> vars = Map.of(
                "NETTY_PROFILE", "prod",
                "NETTY_BIND_HOST", "127.0.0.1",
                "NETTY_PORT", "8443",
                "NETTY_TLS_ENABLED", "false");

        assertThrows(IllegalArgumentException.class,
                () -> NettySettings.Settings.from(vars));
    }

    @Test
    void watermarkCaoPhaiLonHonThap() {
        assertThrows(IllegalArgumentException.class,
                () -> NettySettings.Settings.from(Map.of(
                        "NETTY_PROFILE", "dev",
                        "NETTY_WRITE_LOW_BYTES", "1024",
                        "NETTY_WRITE_HIGH_BYTES", "512")));
    }
}
~~~

These tests verify **configuration policy**. They instantiate no `EventLoopGroup`, need no real certs, and never call `bind()`, keeping them fast and deterministic.

### 9.2. Testing the Pipeline with EmbeddedChannel

`EmbeddedChannel` simulates fragmented TCP byte chunks entering decoders and checks outbound data from handlers. This test isolates **protocol logic** from TLS and real sockets:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ConfigurableNettyServerTest {
    @Test
    void frameBiChiaNhoVanTraLoiTheoLengthPrefix() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        64 * 1024 + 4, 0, 4, 0, 4),
                new LengthFieldPrepender(4),
                new ConfigurableNettyServer.CommandHandler());

        try {
            // 00 00 00 04 50 49 4E 47 = length 4 + "PING".
            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 0}));
            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 4, 'P'}));
            assertNull(channel.readOutbound());

            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {'I', 'N', 'G'}));

            ByteBuf result = channel.readOutbound();
            assertNotNull(result);
            try {
                assertEquals(4, result.readInt());
                assertEquals("PONG",
                        result.toString(StandardCharsets.UTF_8));
            } finally {
                result.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies framing and response logic, **not** `ServerBootstrap.bind()`, TCP readiness, TLS handshakes, or thread counts. Add profile-specific integration tests in staging-like environments: verify bound port, accepted/rejected connections, client cert trust, failed handshakes on bad certs, oversized frame handling, idle timeouts, and shutdown.

Specifically, keep immutable `Settings` unit tests isolated from CI runner environment variables. Because `from(Map<String,String>)` takes explicit inputs, tests behave identically everywhere.

## 10. Managing Startup, Readiness, and Shutdown Across Environments

A diagnosable startup flow has clear stages:

~~~text
LOAD SETTINGS
    │
    ▼
VALIDATE CONFIG + CERT/KEY
    │
    ├── error → FAILED STARTUP (do not open port)
    │
    ▼
CREATE TLS CONTEXT, EVENT LOOP GROUPS
    │
    ▼
CONFIGURE BOOTSTRAP + CHILD PIPELINE
    │
    ▼
BIND LISTENING ADDRESS
    │
    ├── bind fail → CLEANUP + FAILED STARTUP
    │
    ▼
BIND SUCCESS
    │
    ▼
CHECK APP DEPENDENCIES / APPLICATION READINESS
    │
    ▼
READY TO SERVE
    │
    ▼
DRAIN → CLOSE CHILD CHANNELS → SHUTDOWN GROUPS
~~~

**Never equate bind success with full application readiness.** A server can open its port while still disconnected from its database, still loading business metadata, or otherwise unready for requests. Orchestrator readiness probes (e.g., Kubernetes) must check complete serving prerequisites rather than a "listening" log line.

When stopping the server, the application must:

- Stop accepting new connections by closing the listening channel.
- Stop taking new work and wait for in-flight requests to finish within a deadline.
- Close open child channels (e.g., tracked via `ChannelGroup`) and cancel business tasks per policy.
- Call `shutdownGracefully()` on boss/worker groups and await on a lifecycle-coordination thread, avoiding `sync()/await()` inside EventLoop callbacks.
- Measure shutdown duration and log remaining unfinished tasks; if exceeding deadline, force-close cleanly.

The illustrative server in Section 5 handles **releasing `EventLoopGroup`s in `finally`**. It omits health endpoints, shutdown hooks, child channel draining, and TLS rotation; add those operational features when deploying to production.

## 11. Common Configuration Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Works in dev, fails to bind in prod | Invalid host/port, missing permissions, port occupied | Check profile, deployment address, and `bind` future error |
| Clients fail TLS handshake | Bad cert/key, wrong trust, hostname verification, protocol mismatch | Inspect TLS handler, handshake outcome, client trust/hostname |
| TCP connects yet app never replies | Framing mismatch across endpoints, incomplete bytes, bad decoder | Compare wire formats and test split frames in `EmbeddedChannel` |
| One environment gets unexpected worker count | Derived from CPU without cap | Log non-sensitive thread/config metrics and benchmark |
| Increasing workers leaves latency high | Synchronous JDBC or CPU task blocking EventLoop | Profile handler durations and offload heavy work |
| Memory grows when peers read slowly | Watermarks not throttling producers/business queues | Monitor writability events, backlog, and in-flight requests |
| Env changes don't update port | JVM reads config only at startup | Restart or implement explicit reload support |
| Staging hits production downstream | Wrong endpoint/secret configured for profile | Scope secrets by environment, enforce RBAC, isolate networks |
| Bind succeeds yet readiness fails | External dependencies not ready | Separate liveness, listening state, and app readiness |
| Server stops yet process hangs | Groups/tasks/child channels unclosed | Verify complete shutdown path and enforce deadlines |

## 12. Applied Scenario and Self-Check Questions

A team builds a Netty gateway serving 15,000 TCP devices. On laptops, the gateway runs on `127.0.0.1:9000`; staging and production run in isolated clusters with TLS certificates provisioned by secrets management, a 64 KiB payload cap, and replies sent only after storage confirms persistence.

A sound startup design uses an **immutable `Settings` class** validating profiles and security rules; `ServerBootstrap` receives matching transport settings, while `childHandler` installs pipelines with `SslHandler`, frame decoder, authentication, and business handler. Worker count and watermarks are sized from load tests; business ACKs are emitted only after storage completes. During rollouts, health/readiness transitions to ready only once both bind and all serving dependencies succeed.

Self-check questions:

1. **Should `0.0.0.0:8443` be hardcoded across every profile?** No. Bind address and port belong to deployment config and must be declared and validated per environment.
2. **Is `NETTY_TLS_ENABLED=true` enough to secure production?** No. You still need valid certificates/trust, authentication/authorization, resource caps, and protocol policies.
3. **Does changing `NETTY_WORKER_THREADS` require restarting the server in the example?** Yes. Configuration is loaded once at process startup.
4. **Do `SO_BACKLOG` and `WRITE_BUFFER_WATER_MARK` both go in `childOption`?** No. Backlog belongs to the parent listening channel; watermarks belong to child channels.
5. **Can `bind().sync()` be called inside `channelRead0()`?** No. It can block the EventLoop and stall all other connections.
6. **When staging has an invalid cert, should the server bind first and fix it later?** No. Validate and build the TLS context prior to bind so startup fails fast.
7. **Does environment-based config replace protocol testing?** No. You still need tests for framing, `ByteBuf` ownership, error paths, backpressure, and real-socket integration tests.

**Remember:** Organizing bootstrap config by environment means **loading config from clear sources with explicit precedence, validating prior to bind, passing immutable settings into `ServerBootstrap`/pipelines, monitoring true readiness, and shutting down cleanly per lifecycle**. Netty supplies the async networking engine; the application remains responsible for security, resource policies, protocol contracts, and safe multi-environment deployment.
