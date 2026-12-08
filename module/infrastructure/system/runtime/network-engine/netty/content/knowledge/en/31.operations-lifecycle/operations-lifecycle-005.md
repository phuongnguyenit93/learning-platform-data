# Drain Outbound Data with a Bounded Deadline

## Objectives

When a Netty service stops, restarts, or replaces a connection, already-accepted messages may still sit in the application's queue or in the Channel's outbound buffer. Closing the Channel immediately can drop those messages. Waiting indefinitely for every write to complete leaves shutdown vulnerable to hanging on a slow peer, a broken connection, or a producer that keeps sending data.

Outbound drain is the process of stopping new work, completing already-accepted writes in a controlled manner, and then closing the connection. The procedure must have a bounded deadline. When time runs out, the system closes remaining connections, records unfinished work, and proceeds with shutdown.

After this lesson, you will be able to:

- Distinguish the application's outbound queue, Netty's outbound buffer, and data processed by the transport.
- Design drain states to block new writes and track pending writes.
- Use ChannelFuture, flush, and EventLoop to close a Channel after writes complete.
- Apply a shared deadline across multiple Channels and handle timeouts or write failures.
- Explain the limits of write futures for TCP, UDP, and TLS.

## What Does Drain Actually Guarantee?

A sending path typically has multiple layers:

1. The producer creates a message and may place it in an application queue.
2. The application calls write or writeAndFlush. Netty passes the message through the outbound pipeline and may hold data in the outbound buffer.
3. When flush is called, Netty asks the transport to execute pending write operations.
4. The transport and operating system handle the data according to protocol mechanics.

Drain must control at least two places observable by the application: application-managed queues and the ChannelFutures returned from writing into Netty. Netty does not provide a public, stable API for applications to inspect the entire internal contents of ChannelOutboundBuffer. Therefore, track write operations directly at the write call site.

A successful write future means the write operation completed under Netty's pipeline and transport contract. For TCP, this typically indicates data was handed down to the transport or accepted by the OS for writing; it does not prove the remote application read or processed the message. TCP ACKs also only acknowledge at the TCP layer. If business logic requires processing confirmation, the application protocol must provide its own ACK, usually tied to a message ID or sequence number.

For UDP, a successful write does not guarantee the datagram reached its destination. UDP has no built-in delivery acknowledgment mechanism. Hence, define the drain goal accurately: completing local write operations per Netty's contract, or awaiting business acknowledgment from the peer. These two goals have different durations and mechanisms.

## States and Shutdown Ordering

A Channel or connection should have explicit lifecycle states. A minimal model includes:

| State | Meaning | Write Behavior |
|---|---|---|
| ACTIVE | Connection receives and sends work normally | Accepts new writes |
| DRAINING | Finishing already-accepted work | Rejects or redirects new writes |
| CLOSING | Timed out or finished draining, closing Channel | Accepts no writes |
| CLOSED | Channel is closed | Accepts no writes |

Transitioning from ACTIVE to DRAINING must have a clear synchronization point. If another thread can still append messages to the queue after drain has snapshotted pending writes, drain may report completion while new data remains. Either place a write gate at the business layer or route all write-acceptance decisions onto the Channel's EventLoop. In either case, ensure no producer slips past the gate once drain starts.

For a server, the usual sequence is:

1. Mark the instance not ready to receive new traffic and wait for the load balancer to stop routing to it if the system includes that step.
2. Close ServerChannel to stop accepting new connections. This does not automatically close already-accepted child Channels.
3. Block new business requests on existing connections; complete or cleanly cancel in-flight requests per their deadlines.
4. Stop outbound producers, push any remaining valid messages from application queues into the Channel via write, and call flush.
5. Wait for tracked write futures to finish. Close the Channel upon completion or deadline expiration.
6. After Channels are closed or forced closed, shut down the EventLoopGroup and release associated resources.

This ordering prevents confusing listener closure with closing all connections. It also separates stopping incoming traffic from completing outbound data.

## Bounded Deadline

Use one shared deadline for the entire shutdown process. When starting drain, capture a timestamp with System.nanoTime(), then calculate remaining time for each phase:

~~~java
long startedAt = System.nanoTime();
long budgetNanos = timeout.toNanos();

long remainingNanos = budgetNanos - (System.nanoTime() - startedAt);
if (remainingNanos <= 0) {
    // Time budget has expired.
}
~~~

System.nanoTime() is a monotonic clock suitable for measuring elapsed intervals. Do not use currentTimeMillis() for timeout calculations because the system clock can be adjusted. The snippet above assumes timeout is a finite, valid Duration small enough to convert to nanoseconds.

Do not grant a fresh full timeout to each phase. If shutdown has a 30-second budget, giving 30 seconds per step can push total time far past the intended limit. Each step must receive only the remaining time from the shared deadline.

A per-Channel timeout can be set to bound write wait time, but it must be capped by the process's overall deadline. When the shared deadline expires, close all remaining Channels rather than letting individual timeouts keep running.

## Tracking Write Futures and Flushing

A controllable implementation pattern is recording the ChannelFuture of every write operation, stopping producers, capturing the final list of futures, calling flush, and combining the futures into a single drain result. The example below illustrates waiting on writes already handed to the Netty pipeline:

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoop;
import io.netty.util.concurrent.PromiseCombiner;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static ChannelFuture drainAndClose(
        Channel channel,
        List<ChannelFuture> outstandingWrites,
        Duration timeout) {

    EventLoop loop = channel.eventLoop();
    ChannelPromise result = channel.newPromise();

    Runnable beginDrain = () -> {
        if (!channel.isOpen()) {
            result.trySuccess();
            return;
        }

        long timeoutNanos = timeout.toNanos();
        if (timeoutNanos <= 0) {
            closeAndComplete(channel, result,
                    new TimeoutException("Outbound drain deadline expired"));
            return;
        }

        ScheduledFuture<?> deadlineTask = loop.schedule(() -> {
            closeAndComplete(channel, result,
                    new TimeoutException("Outbound drain timed out"));
        }, timeoutNanos, TimeUnit.NANOSECONDS);

        PromiseCombiner combiner = new PromiseCombiner(loop);
        for (ChannelFuture write : outstandingWrites) {
            combiner.add(write);
        }

        ChannelPromise writesDone = channel.newPromise();
        combiner.finish(writesDone);

        // Push pending writes in the outbound pipeline down to the transport.
        channel.flush();

        writesDone.addListener(done -> {
            deadlineTask.cancel(false);
            // Close even on write error; result completes only after close finishes.
            closeAndComplete(channel, result,
                    done.isSuccess() ? null : done.cause());
        });
    };

    if (loop.inEventLoop()) {
        beginDrain.run();
    } else {
        try {
            loop.execute(beginDrain);
        } catch (RejectedExecutionException rejected) {
            closeAndComplete(channel, result, rejected);
        }
    }

    return result;
}

private static void closeAndComplete(
        Channel channel,
        ChannelPromise result,
        Throwable drainFailure) {

    channel.close().addListener(close -> {
        if (drainFailure != null) {
            if (!close.isSuccess() && close.cause() != null
                    && close.cause() != drainFailure) {
                drainFailure.addSuppressed(close.cause());
            }
            result.tryFailure(drainFailure);
        } else if (close.isSuccess()) {
            result.trySuccess();
        } else {
            result.tryFailure(close.cause());
        }
    });
}
~~~

This covers waiting and closing a single Channel, not the entire server shutdown coordinator. Before calling this method, the application must finish the following:

- Transition state to DRAINING and block new producers.
- Drain application-managed outbound queues: send remaining valid messages via write while saving every returned ChannelFuture.
- Combine that list with futures from writes submitted earlier that have not yet finished.
- Ensure outstandingWrites is the final snapshot and no thread adds more writes after the snapshot.

PromiseCombiner completes the aggregate promise once component futures complete; if a write operation fails, the error propagates through the aggregate promise. The deadline is scheduled on the EventLoop so closing the Channel executes on the Channel's own thread. The returned result tells the caller whether drain succeeded or failed.

In production code, validate input timeouts, handle the case where the EventLoop no longer accepts tasks, and ensure callers observe result. If the deadline fires before writes complete, the timeout callback closes the Channel. Write completion callbacks may run afterward; using trySuccess and tryFailure ensures the result is decided only once. Closing a Channel multiple times can be handled per lifecycle idempotency, though close causes should still be clearly recorded.

The helper starts counting timeout when beginDrain runs. If the application spends time processing queues beforehand, start the shared deadline when transitioning to DRAINING and pass the remaining time into each step.

## Managing Multiple Channels

A server typically has one ServerChannel and many child Channels. Maintain a set of active child Channels, such as via ChannelGroup or an application-managed registry. ChannelGroup is convenient for iterating, broadcasting, or closing multiple Channels; the future returned from the group's close indicates when closing the Channels has completed.

However, calling close on ChannelGroup does not create an outbound drain procedure on its own. Before closing the group, each child Channel still needs to stop accepting new writes, flush, and await tracked writes. A coordinator can:

- Hold a shared server deadline.
- Dispatch drain commands to each child Channel on its respective EventLoop.
- Collect drain results from each Channel.
- Immediately close remaining Channels when the shared deadline expires.
- Shut down EventLoopGroup only after Channels have been handled and results recorded.

Do not wait sequentially on each Channel with a full timeout. With hundreds of connections, that multiplies shutdown duration by connection count. Start draining in parallel across each Channel's EventLoop and await results under one shared deadline.

If one Channel gets stuck, the shared deadline lets other Channels complete without being held back indefinitely. Aggregate results should distinguish how many Channels drained cleanly, timed out, or hit write failures.

## Backpressure During Drain

Channel.isWritable() reflects writability based on WriteBufferWaterMark thresholds. When outbound data exceeds the high watermark, the Channel can become unwritable; when it drops below the low watermark, writability can return and Netty fires channelWritabilityChanged.

This is a signal for producers to throttle sending rates. It is not a signal that drain has completed. A writable Channel can still have pending data; an unwritable Channel can become writable again as the transport drains data.

During DRAINING, producers should stop creating new work. If business queues still hold items, decide explicitly which messages get sent within the remaining budget, which move to durable storage, and which are dropped. Never retry indefinitely on an unwritable or closing Channel.

When discarding a message not yet handed to the pipeline, the application still owns that message. If the message uses reference counting, release it exactly once, such as via ReferenceCountUtil.release(message). Once a message has been passed into the outbound pipeline, follow Netty and pipeline handler ownership rules; do not release it an extra time if ownership has already been transferred.

## TCP, UDP, and TLS

**TCP:** a completed write future does not mean the peer processed the data. If business guarantees are needed, send a message ID and wait for an application-layer ACK. ACKs need their own deadline and must fit inside the shutdown budget. For a disconnected peer, pending writes may fail; the application must decide whether to persist messages to a durable queue or report failure to the caller.

**UDP:** there is no concept of waiting for the peer to receive a datagram via a write future. Drain can only bound and finish local send operations supported by Netty. If business logic requires confirmation, design application-layer ACKs, bounded retries, and deduplication.

**TLS:** if a Channel uses SslHandler, close ordering must account for pending encrypted data and TLS close_notify. Let the outbound pipeline handle TLS closure per your Netty version's API, configure an appropriate TLS close timeout, and reserve remaining budget for this step. Closing the transport immediately before required TLS steps finish can cause an unclean session termination. Even if TLS close_notify completes, that still does not prove the peer application processed every business message.

## Relationship to shutdownGracefully

Only after stopping connection acceptance, completing or force-closing child Channels, and handling outbound writes should the application call EventLoopGroup.shutdownGracefully(quietPeriod, timeout, unit). This method coordinates stopping EventLoops with a configured quiet period and maximum timeout.

shutdownGracefully ends the lifecycle of the EventLoopGroup; it does not replace managing business queues, tracking write futures, or waiting for application-layer ACKs. Called too early, the application may lack an available EventLoop to run pending drain steps. Called too late—or if a handler blocks the EventLoop—timeouts scheduled on the EventLoop can also execute late.

## Testing Critical Branches

Use EmbeddedChannel to verify handler logic and Channel states in reproducible scenarios. Decouple the coordinator from the real clock to control deadlines in unit tests.

| Scenario | What to Verify |
|---|---|
| No pending writes | Drain completes and Channel is closed |
| Multiple writes | Closed only after tracked writes finish |
| One write fails | Drain result reports failure and Channel is closed |
| Writes fail to finish before deadline | Timeout result, Channel is closed |
| Producer writes after entering DRAINING | New writes are rejected or handled per defined policy |
| One slow child Channel | Shared deadline still terminates server shutdown |
| Message dropped from application queue | Reference-counted resources are released exactly once |

Beyond unit tests, add integration tests with a peer intentionally reading slowly, a peer disconnecting mid-write, and a peer not sending business ACKs. These scenarios distinguish transport-level write completion from application-level processing confirmation.

## Production Observability

A drain procedure should leave enough telemetry to explain why shutdown completed or was forced to terminate. Useful metrics include:

- Time from entering DRAINING until completion.
- Active Channel count when drain starts and remaining Channel count when the deadline expires.
- Pending write count, bytes in application queues, and failed write count.
- Messages dropped or moved to durable queues.
- Channels closed by completion, write failure, and timeout.
- In-flight requests when the instance stopped accepting new traffic.

Logs should include channel ID, state, pending counts, and termination cause. Avoid logging sensitive message payloads. When a timeout occurs, state clearly whether it timed out waiting on local writes or waiting on business ACKs.

## Common Design Mistakes

- **Closing Channel immediately after write:** a write newly submitted to the pipeline may not have finished; track futures and flush.
- **Calling only flush and assuming completion:** flush initiates writing pending data; it does not prove write operations finished.
- **Relying on isWritable to confirm empty buffers:** writability serves watermark-based backpressure, not drain status.
- **Waiting indefinitely for all writes:** a slow peer can hold shutdown forever; always enforce a deadline.
- **Granting a fresh timeout per Channel:** total shutdown time can scale with connection count; use a shared deadline.
- **Calling shutdownGracefully too early:** EventLoopGroup may stop before the coordinator finishes draining.
- **Treating a successful write future as a business ACK:** this assumes delivery guarantees stronger than Netty and TCP provide.

## Practice Exercise

A Netty server has 200 child Channels. During a new release deployment, the server must stop accepting new connections, let in-flight requests finish, and send out all already-accepted outbound messages within at most 20 seconds.

Design a shutdown coordinator meeting these requirements:

1. Transition the instance to not ready and close ServerChannel.
2. Block producers from creating new outbound messages on child Channels.
3. Track ChannelFutures of all accepted writes and call flush.
4. Wait for Channels to drain in parallel under a 20-second deadline using a monotonic clock.
5. When the deadline expires, close remaining Channels and log the count of incomplete writes.
6. Only afterward call shutdownGracefully on EventLoopGroup.
7. Write tests covering all writes succeeding, one write failing, and one Channel failing to finish before the deadline.

When evaluating the design, also answer: does the system need TCP-level write completion or business ACKs from peers? The answer determines whether tracking ChannelFutures suffices or whether extra budget must be reserved for an application acknowledgment protocol.
