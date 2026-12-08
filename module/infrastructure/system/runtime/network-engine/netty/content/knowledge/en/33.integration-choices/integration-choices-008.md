# Sharing vs. Splitting EventLoops Across Components

When a Netty application has multiple networking components—such as a public API, an admin API, clients calling external services, and internal connections—the architecture must decide which components share an **EventLoopGroup** and which get dedicated I/O groups. This decision directly affects latency, load capacity, fault isolation, and resource lifecycle management.

The key principle is: a single **EventLoop** can serve multiple **Channels**, while an **EventLoopGroup** manages multiple **EventLoops**. Sharing a group saves threads and simplifies operations. Splitting groups establishes clearer resource boundaries when workloads have different traffic profiles, latency targets, or lifecycles. Choose based on load characteristics and observed metrics rather than the number of boxes in an architecture diagram.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **EventLoop**, **EventLoopGroup**, and **Channel**, and describe their relationships.
- Explain what happens when multiple servers, clients, or application components share an **EventLoopGroup**.
- Choose between sharing and splitting I/O groups based on load, latency, reliability, and lifecycle.
- Identify risks when a handler blocks an event loop or queues excessive work.
- Organize initialization, monitoring, and shutdown of event loop groups properly.

## 1. Understanding EventLoop and EventLoopGroup Properly

A **Channel** represents a connection or an I/O channel. With TCP, each accepted connection typically gets its own channel; the listening socket also has its own channel. With UDP, a channel typically represents a datagram socket and can exchange data with multiple remote addresses.

An **EventLoop** is the loop processing I/O and scheduled tasks. In NIO transports, it is typically tied to a single thread that selects I/O events, invokes corresponding callbacks, and executes queued tasks. This model lets Netty avoid allocating one thread per connection.

An **EventLoopGroup** manages a collection of event loops. When a channel registers with a group, the group chooses an event loop to serve that channel. Once registered, the channel remains bound to that chosen event loop for the lifetime of its registration. One event loop can serve many channels.

~~~mermaid
flowchart TB
    G["EventLoopGroup"]
    G --> L1["EventLoop A · thread A"]
    G --> L2["EventLoop B · thread B"]
    G --> L3["EventLoop C · thread C"]
    L1 --> C1["Channel 1"]
    L1 --> C2["Channel 2"]
    L2 --> C3["Channel 3"]
    L2 --> C4["Channel 4"]
    L3 --> C5["Channel 5"]
~~~

The diagram illustrates a group with three event loops. Each channel is assigned to one loop; multiple channels can share one loop. Which loop the group picks is determined by the group's selection strategy. Never build assumptions that every application component receives its own thread or that channels are split strictly evenly across loops.

In a typical pipeline, handlers are invoked on the channel's event loop. Consequently, handlers for multiple channels bound to the same event loop may run sequentially on the same thread. This is how Netty reduces synchronization and thread-switching overhead. A handler configured with a separate executor is a different case, covered in Section 6.

### EventLoopGroup Is Not a Single EventLoop

In architectural discussions, the phrase "sharing an EventLoop" is sometimes used to refer to two distinct decisions:

1. **Sharing an EventLoopGroup:** multiple components register channels into the same group. The group may have multiple event loops and distribute channels across them.
2. **Running on the exact same EventLoop:** channels are bound to the same loop and therefore share that loop's I/O processing thread.

Normally, applications share at the **EventLoopGroup** level, letting Netty choose the loop for each channel. When multiple channels land on the same loop, they still share that thread's processing capacity. If you need a predictable resource allocation boundary between two groups of components, consider creating separate groups.

## 2. What Does Sharing an I/O Group Mean?

Suppose an application has three components:

- A public API accepting user connections.
- An internal API exchanging data with services in the same system.
- A Netty client opening outbound connections to a payment service.

If all three share one **EventLoopGroup**, their channels register onto the same set of event loops. Some public API channels may land on loop A, some internal channels on loop B, and outbound client channels may also be placed on one of the group's loops. An application component does not own dedicated threads simply because it has its own **Bootstrap** or **ServerBootstrap**.

~~~mermaid
flowchart TB
    G["Shared I/O EventLoopGroup"]
    API["Public API channels"] --> G
    INT["Internal API channels"] --> G
    OUT["Outbound client channels"] --> G
    G --> A["EventLoop A"]
    G --> B["EventLoop B"]
    G --> C["EventLoop C"]
~~~

Such sharing usually works well when components have similar traits:

- Handlers primarily perform asynchronous I/O and complete quickly.
- Component loads do not create heavy contention on the same threads.
- They have similar latency targets and priority levels.
- They can share configuration, monitoring policies, and resource shutdown timing.

Sharing does not mean all channels run on one thread. Conversely, it does not guarantee each component receives a fixed slice of the group. If the public API experiences a traffic spike, its channels can consume most of the group's processing capacity and raise latency for other components.

## 3. When Should You Share?

Sharing a group is a sensible starting point for I/O components with similar operational profiles. It reduces thread count, cuts down configuration to monitor, and avoids creating many small underutilized pools.

For example, an application has several internal servers handling short TCP connections with non-blocking handlers and matching latency targets. These servers can share a worker group. A client **Bootstrap** calling internal services can also use that group if its load and operational profile are similar.

~~~java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup sharedIoGroup = new NioEventLoopGroup();

ServerBootstrap publicApi = new ServerBootstrap()
    .group(bossGroup, sharedIoGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new PublicApiInitializer());

ServerBootstrap internalApi = new ServerBootstrap()
    .group(bossGroup, sharedIoGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new InternalApiInitializer());

Bootstrap upstreamClient = new Bootstrap()
    .group(sharedIoGroup)
    .channel(NioSocketChannel.class)
    .handler(new UpstreamClientInitializer());

// Start the bootstraps here.
// The application lifecycle owner closes channels first,
// then shuts down each group exactly once.
~~~

`PublicApiInitializer`, `InternalApiInitializer`, and `UpstreamClientInitializer` are application-defined pipeline configurators. The example highlights passing the same `sharedIoGroup` into multiple bootstraps. `bossGroup` accepts incoming connections for the servers; `sharedIoGroup` serves accepted child channels and outbound client channels.

Key benefits:

- Fewer threads than creating a dedicated group per component.
- Centralized event loop count configuration and monitoring.
- Better utilization of processing capacity as load shifts across components over time.
- Easy reuse of application-level initialization and shutdown mechanisms.

Only share when handlers do not block the event loop. A handler executing synchronous database queries, waiting long on locks, reading files synchronously, or running long computations can stop the I/O thread from serving all channels bound to that loop. When a group is shared, that impact can spill across multiple components.

## 4. When Should You Split EventLoopGroups?

Splitting groups creates separate sets of event loops and threads. This helps when you need to limit cross-component interference.

~~~mermaid
flowchart TB
    API["Public API"] --> PG["Public I/O group"]
    ADMIN["Admin API"] --> AG["Admin I/O group"]
    UP["Upstream client"] --> UG["Outbound I/O group"]
    PG --> P1["Public loop A"]
    PG --> P2["Public loop B"]
    AG --> A1["Admin loop A"]
    UG --> U1["Outbound loop A"]
    UG --> U2["Outbound loop B"]
~~~

Signs to consider splitting:

- **Different latency requirements:** transactional APIs require consistent low latency, whereas data-sync connections generate bursty batch load.
- **Different reliability levels:** an external integration or component with less-controlled handlers should not easily slow down critical paths.
- **Different traffic patterns:** one group handles many long-lived connections with steady traffic; another handles short-lived connections with sharp spikes.
- **Need independent tuning:** each group needs different event loop counts, transport options, or monitoring policies.
- **Different lifecycles:** one component deploys, restarts, or stops independently and must close its own network resources.
- **Need blast-radius containment:** failures or abnormal traffic spikes in one component should not degrade other components sharing an event loop.

For example, a payment API has strict latency targets while a report-sync client runs in periodic bursts. Splitting groups keeps report-sync traffic from competing with the payment API for I/O threads. However, separate groups do not automatically guarantee quality of service: both groups still share CPU, memory, garbage collection, NICs, and process resources. Combine group separation with load limits, backpressure, timeouts, and measurement.

Never create a separate **EventLoopGroup** per channel or per connection. Each group carries threads and management overhead. Too many tiny groups inflate thread count, context switching, memory usage, and shutdown complexity; they can also contend for CPU without increasing throughput.

## 5. Comparing the Options

| Criterion | Share One EventLoopGroup | Split into Multiple EventLoopGroups |
|---|---|---|
| Thread count | Usually lower | Usually higher |
| Resource utilization | Easy to share capacity across components | Clearer pool boundaries, though pools may over- or under-utilize threads |
| Load isolation | Lower; channels may contend on the same loop | Better at the thread-pool level |
| Configuration tuning | Centralized, simpler | Can tune per component |
| Operations and shutdown | Needs one clear shared owner | Must manage lifecycle per group |
| Complexity | Lower | Higher |
| Appropriate for | Components with similar load and requirements, short handlers | Components with distinct traffic, priorities, or lifecycles |

| Scenario | Initial Choice Direction |
|---|---|
| Multiple internal servers, fast handlers, same latency goal | Share worker group |
| Outbound client and internal server with steady, similar load | Can share group |
| Transactional API and bursty batch sync job | Consider splitting groups |
| External integration with unpredictable traffic | Consider dedicated group and load limits |
| Handler needs to call a blocking library | Offload to a dedicated executor; evaluate splitting groups if I/O contention persists |
| One group per connection | Do not choose; share a group across many channels |

## 6. Isolating Blocking Work from the Event Loop

Splitting **EventLoopGroup** instances across components is not the only way to handle slow work. If the issue is isolated to one specific handler, you can configure that handler to run on a separate **EventExecutorGroup** in the pipeline. This is an executor handling the handler's callbacks, not the channel's I/O event loop group.

~~~java
EventExecutorGroup blockingHandlers = new DefaultEventExecutorGroup(8);

pipeline.addLast("decoder", new RequestDecoder());
pipeline.addLast(
    blockingHandlers,
    "legacyStore",
    new LegacyStoreHandler()
);
pipeline.addLast("encoder", new ResponseEncoder());
~~~

In this example, `LegacyStoreHandler` executes on a separate executor group. This protects the event loop from a blocking step. Design carefully because the handler's callbacks no longer run on the channel's event loop thread. Verify thread-safety of handler state, execution ordering, event forwarding, and executor queue bounds.

If a handler receives a **ByteBuf** and offloads processing to a self-managed async task, ensure the buffer remains valid for the task's entire usage window. You may need to call **retain()** before transferring usage and **release()** exactly once upon completion. Without proper reference-count management, offloading causes use-after-release errors or memory leaks.

For CPU-heavy work, use a bounded pool and measure processing duration. For blocking work, use a dedicated executor or asynchronous APIs in the underlying library. Never feed work into an unbounded queue: when arrival rate exceeds processing rate, queues grow, driving up memory consumption and latency.

Practical rules:

- Never call **Future.get()**, **join()**, or synchronous waits on the event loop when results depend on other work.
- Never perform file access, database queries, or synchronous HTTP calls inside I/O handlers.
- Keep callbacks on the event loop short; only perform lightweight state updates and schedule needed work.
- When dispatching back to channel operations, use the appropriate executor/event loop and verify the channel is still open.
- If a handler is shared across multiple channels, share the instance only when thread-safe and properly designed, e.g., annotated with **@Sharable** when meeting Netty's criteria.

## 7. Combining Group Choice with Backpressure

Sharing a group increases the chance that components contend for processing capacity. Splitting groups limits thread contention boundaries, but does not replace backpressure. Every component must still regulate receive rates, processing rates, and pending data volumes.

For inbound traffic, applications can pause reads when processing queues hit thresholds—for instance, via **ChannelConfig.setAutoRead(false)**—and resume reading when the backlog shrinks. For outbound traffic, monitor **Channel.isWritable()** and write buffer watermarks to throttle writes when a channel is backed up.

~~~mermaid
flowchart TD
    IN["Incoming data"] --> Q{"Backlog below threshold?"}
    Q -->|Yes| READ["Continue receiving and processing"]
    Q -->|No| PAUSE["Pause reading or throttle"]
    READ --> DONE["Processing done, release resources"]
    PAUSE --> DRAIN["Workers drain backlog"]
    DRAIN --> LOW{"Backlog reduced?"}
    LOW -->|Yes| RESUME["Resume reading"]
    LOW -->|No| DRAIN
    RESUME --> IN
~~~

When sharing a group, inspect aggregate load and per-component latency. One component might never block an event loop yet still enqueue excessive small tasks, growing the event loop's task queue. In that case, sharing still causes cross-component slowdowns. Group splitting, rate limiting, connection limits, and queue bounds can be combined.

## 8. Managing the Lifecycle of a Shared Group

A single **EventLoopGroup** can be passed to multiple **Bootstrap** or **ServerBootstrap** instances. When doing so, designate one single lifecycle owner responsible for shutting down the group. Do not let individual components call **shutdownGracefully()** on a shared group, because the first component to stop would strip remaining components of channel registration and I/O processing.

The typical application shutdown sequence is:

1. Stop accepting new work and stop accepting new connections on servers.
2. Close or wait for completion of channels according to the application's shutdown policy.
3. Close client channels and release dependent resources.
4. Call **shutdownGracefully()** once for each application-owned group and wait for completion on a lifecycle management thread.

Never wait synchronously for shutdown from the very event loop responsible for performing the close. Avoid calling **sync()** or similar blocking waits inside I/O callbacks. If a framework manages groups on the application's behalf, follow the framework's lifecycle contract and do not shut down framework-owned resources yourself.

When splitting groups, each group needs an explicit owner and shutdown policy. If one component is allowed to stop independently, only that component's dedicated group should shut down at that point. Shared groups remain managed by the shared owner.

## 9. Observing Before Changing Architecture

Do not decide to split groups merely because channel count rises. Measure real behavior and pinpoint what causes latency.

Metrics to monitor:

- Processing latency and response time per component, especially p95 and p99.
- Throughput, active channel count, new connection rate, and connection close rate.
- Handler execution time, task queue dwell time, and event loop scheduling lag.
- Pending task count, executor backlog, and task rejection rate when bounded.
- CPU utilization, garbage collection time, and memory consumption.
- Non-writable channel counts, time spent under backpressure, and pending write bytes.

A practical evaluation workflow:

1. Record a baseline while components run with the current setup.
2. Identify which component's load spikes coincide with latency spikes in another component.
3. Check handlers for blocking calls, long CPU loops, or growing queues.
4. Fix blocking work and bound queues first; re-measure.
5. If significant I/O contention remains and isolation requirements are clear, split the group for the appropriate component.
6. Re-run representative load, comparing latency, throughput, CPU, thread counts, and shutdown behavior.

Splitting groups pays off when it reduces cross-impact without adding excessive thread overhead. If latency does not improve or CPU rises sharply, re-evaluate group sizes, group counts, and the true nature of the bottleneck.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating a new group per connection | Thread count and management overhead spike rapidly | Use a small number of clearly owned groups across many channels |
| Sharing a group among components with blocking handlers | One blocked loop stalls many channels and components | Eliminate blocking or offload; consider splitting groups |
| Assuming every bootstrap gets dedicated threads | Misjudges isolation guarantees | Track which group is actually passed into each bootstrap |
| Every component shuts down the shared group itself | Other components suffer unexpected I/O termination | Assign group ownership to the application lifecycle layer |
| Splitting into too many groups without measuring load | Excess threads, more context switching, harder operations | Split only along validated load or lifecycle boundaries |
| Offloading to an executor with an unbounded queue | Backlog and memory grow unchecked | Enforce bounds, timeouts, backpressure, and rejection policies |
| Looking only at total CPU | Misses an individual overloaded event loop | Track latency and queues per group/loop/component |

## 11. Design Exercise

A Netty service has three traffic flows:

- **public-api**: accepts many TCP connections; handlers decode and validate payloads quickly.
- **report-sync**: connects to partner systems, typically spiking heavily at the end of every hour.
- **admin-api**: few connections; must remain responsive when **report-sync** is overloaded.

Propose a group layout and justify your choice.

One initial design could be:

- Use **publicIoGroup** for the public API.
- Use **reportIoGroup** for the report-sync client, combined with connection limits, timeouts, and backpressure.
- Use a dedicated **adminIoGroup** if administrative commands must stay responsive while other flows spike.
- Use a separate **bossGroup** to accept server connections; each server's worker group matches its identified load boundary.
- Offload blocking report operations to a bounded dedicated executor, even with **reportIoGroup** already separated.

This layout prioritizes isolation. If load measurements show **public-api** and **admin-api** have light traffic, fast handlers, and no strict isolation requirement, those two components could share a group to reduce thread count. Document assumptions, load thresholds, monitoring signals, and conditions that would trigger splitting or merging groups.

## 12. Self-Check

1. An **EventLoopGroup** has three event loops and serves thirty channels. Does every channel have its own thread? Why or why not?
2. Two **Bootstrap** instances share one **EventLoopGroup**. Does that guarantee their channels run on the same event loop?
3. A client handler invokes a synchronous database API. Which channels can be affected if client and server share a group?
4. When should **DefaultEventExecutorGroup** be used for a handler, and what must be checked when moving a handler to another executor?
5. Why doesn't splitting **EventLoopGroup** replace backpressure or queue limits?
6. Who should call **shutdownGracefully()** when multiple components share one group?

### Suggested Answers

1. No. One event loop can serve many channels; the thread bound to a loop processes events for those channels.
2. No. The group picks an event loop per channel. Channels may be assigned to different loops within the same group.
3. Channels attached to the same event loop are blocked directly; when multiple components share a group, latency of other components can also rise due to thread or queue contention.
4. Use when a handler needs blocking processing or separate work off the event loop. Verify thread safety, callback ordering, event forwarding, **ByteBuf** reference counts, and queue bounds.
5. Groups still share CPU, memory, and process resources. If input exceeds processing speed, backlogs still build inside each group.
6. The application-level lifecycle owner or group manager component. Each shared group should be shut down exactly once under a unified policy.

## Operational Takeaways

Start with a small number of **EventLoopGroup** instances with explicit lifecycles. Let components with similar loads and short handlers share groups. Split groups when latency, load, reliability, or lifecycle isolation needs are backed by requirements and metrics. Keep event loops unblocked, bound backlogs, implement backpressure, and monitor per component to make data-driven decisions.
