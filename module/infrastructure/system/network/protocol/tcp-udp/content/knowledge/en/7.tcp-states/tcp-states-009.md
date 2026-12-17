# Distinguishing High TIME-WAIT from CLOSE-WAIT Leaks

When inspecting a TCP server, you may see thousands of sockets in the `TIME-WAIT` state or a group of `CLOSE-WAIT` sockets lasting for a very long time. Both states appear during connection termination, yet their operational meanings are very different.

`TIME-WAIT` is usually a normal state on the side that actively closes a connection. The kernel holds this state for an interval to handle old segments still on the network and to resend the final ACK if FIN is retransmitted. High `TIME-WAIT` counts can reflect an application creating and closing many short-lived connections.

`CLOSE-WAIT` appears after the local host receives a FIN from the peer. TCP has notified the application that the peer ended its sending direction, yet the local application has not closed the socket or still holds references keeping the socket open. If `CLOSE-WAIT` grows continuously and persists for a long time, it is usually a sign to investigate EOF handling, error paths, or cleanup in the application.

After this lesson, you will be able to:

- Explain the conditions for entering `TIME-WAIT` and `CLOSE-WAIT`.
- Distinguish TCP state remaining in the kernel from file descriptors/handles held by a process.
- Recognize why many `TIME-WAIT` sockets do not automatically mean a socket leak.
- Narrow down causes keeping sockets stuck in `CLOSE-WAIT`.
- Use `ss`, `lsof`, `netstat`, PowerShell, and Wireshark to locate processes and inspect FIN/ACK.
- Choose remediation based on evidence instead of arbitrarily lowering timeouts or restarting the service.

## 1. Two States, Two Meanings

TCP is a bidirectional protocol. Each endpoint can end its own sending direction independently of the peer's sending direction. When an endpoint sends FIN, it signals there is no more data to send in that direction. The peer acknowledges FIN with ACK, and once the application reads all received data, a read operation typically returns EOF.

Two states to distinguish:

| State | What Has Happened? | What Is Still Pending? |
|---|---|---|
| `TIME-WAIT` | Local host completed the final closing step and is holding TCP state after an active close | Wait timer expiration to handle old segments and FIN retransmissions |
| `CLOSE-WAIT` | Local host received FIN from the peer and ACKed that FIN | Local application needs to end its sending direction/close the socket when finished |

`TIME-WAIT` is usually the outcome of a properly closed connection. Prolonged `CLOSE-WAIT` usually indicates the application has not fully reacted to the peer closing its sending direction.

## 2. The Path to TIME-WAIT

In a standard closing sequence, the active-closing side sends FIN first. After FIN is ACKed and the peer's FIN arrives, it sends the final ACK and enters `TIME-WAIT`.

```mermaid
sequenceDiagram
    participant A as Active Closer
    participant B as Peer
    A->>B: FIN
    B->>A: ACK
    Note over B: B may still send data
    B->>A: FIN
    A->>B: Final ACK
    Note over A: TIME-WAIT
```

The active closer typically passes through these states:

```text
ESTABLISHED
    |
    | send FIN
    v
FIN-WAIT-1
    |
    | FIN ACKed
    v
FIN-WAIT-2
    |
    | receive peer FIN, send final ACK
    v
TIME-WAIT
    |
    | wait timer expires
    v
CLOSED
```

`TIME-WAIT` serves two important purposes:

1. **Letting old segments expire from circulation:** TCP avoids mistaking a delayed segment from an old connection for data belonging to a new connection reusing the same four-tuple of addresses/ports.
2. **Being able to re-acknowledge the final FIN:** if the final ACK is lost and the peer retransmits FIN, the side in `TIME-WAIT` still retains state to resend ACK.

In the traditional TCP model, the wait duration is described as 2 MSL (Maximum Segment Lifetime). Actual duration and display behavior depend on the TCP stack and OS. Applications should not assume a fixed number across all machines.

### 2.1. Why Is TIME-WAIT Usually Not a File Descriptor Leak?

After an application closes a socket, the process's file descriptor or socket handle can already be released. The kernel still retains a TCP state structure in `TIME-WAIT` until the required duration expires. Therefore, a `TIME-WAIT` socket is not necessarily a descriptor that the application can still read from or write to.

If a service continuously creates short-lived connections and acts as the active closer, `TIME-WAIT` counts can be high. This can be normal load. Check the rate of new connections, peer count, ephemeral source ports, and actual resources before concluding there is a leak.

## 3. The Path to CLOSE-WAIT

`CLOSE-WAIT` appears on the side receiving FIN. When the peer sends FIN, the local host's TCP acknowledges FIN and surfaces EOF to the application once received data is drained. The connection can still send data in the reverse direction, because FIN only terminates the peer's sending direction.

```mermaid
sequenceDiagram
    participant P as Peer
    participant A as Local App / TCP
    P->>A: FIN
    A->>P: ACK
    Note over A: TCP transitions to CLOSE-WAIT
    Note over A: App reads remaining data and receives EOF
    A->>P: FIN when app closes send direction/socket
    P->>A: ACK
```

On the local side, state normally transitions from `ESTABLISHED` to `CLOSE-WAIT`. When the application calls `close()` or completes an appropriate shutdown, TCP emits FIN and advances to `LAST-ACK`. Once the FIN is acknowledged, the connection state ends.

Crucially, the kernel cannot decide on its own when the application has finished handling the protocol. The application might need to read final data, write logs, finish work, or send a reply before closing. If the code forgets to close the socket, holds the socket in a long-lived structure, or gets stuck during processing, `CLOSE-WAIT` can linger for a long time.

## 4. Why Are Many CLOSE-WAIT Sockets a Sign Worth Investigating?

A brief `CLOSE-WAIT` socket can be completely valid. The application needs a moment to finish reading data, handle EOF, and end its sending direction. Problems arise when counts grow steadily, socket ages are long, or the owning process never releases them.

Common causes:

- **Not handling EOF:** the `recv()` loop does not detect empty reads (EOF) or does not branch to socket cleanup.
- **Missing cleanup on exceptions:** error-handling code returns from a function without running `finally`, a context manager, or an equivalent RAII mechanism.
- **Sockets retained in a pool or collection:** the connection was closed by the peer, yet the application keeps a reference and never evicts the socket from the pool.
- **Stuck workers:** processing threads are waiting on I/O, locks, queues, or other tasks and never reach the close step.
- **Unclear ownership:** multiple components use the socket with no single component responsible for final closure.
- **Duplicated or inherited descriptors:** another process/worker still holds a reference to the same socket, so closing one descriptor does not release the kernel socket.

When `CLOSE-WAIT` accumulates, rising socket/descriptor counts can exhaust file descriptors, socket handles, memory, and related resources. The application may also keep accepting new connections with degraded capacity due to retained resources.

## 5. Operational Comparison

| Observation | TIME-WAIT | CLOSE-WAIT |
|---|---|---|
| Who sent FIN first? | Usually the local side actively closed | The peer sent FIN to the local side |
| Has the local app called close? | Usually already closed its application reference | Usually has not closed the socket or still holds references |
| Does an application descriptor remain? | Usually no descriptor remains bound to that TCP socket | Usually a socket remains attached to a process/descriptor |
| Can it be normal? | Yes, very common with short-lived connections | Yes, during a brief cleanup window |
| When is it concerning? | When volume pressures ports/resources or diverges from load | When sockets persist for a long time, grow steadily, or concentrate in a specific process |
| Direction to investigate | Connection creation/close rate, connection reuse, client/server split | EOF handling, exceptions, workers, pools, and socket references |

Do not apply the same fix to both states. Restarting the application can make `CLOSE-WAIT` sockets belonging to that process disappear, but it only masks the cleanup bug; it does not fix why the code retains sockets. For `TIME-WAIT`, restarting the application usually does not clear kernel state waiting for the timer to expire.

## 6. Example: API Service with Many TIME-WAIT Sockets

A client calls an API by opening a new TCP connection for each request, sending a small request, reading the response, and actively closing the connection. With many clients, the server or client can display many `TIME-WAIT` sockets.

Investigation should examine:

1. New connections per second and connection reuse ratio.
2. Which machine acts as the active closer and why.
3. How `TIME-WAIT` counts change with load and after load drops.
4. Whether there is ephemeral source port exhaustion, bind errors, or failures opening new connections.
5. Whether application-layer keep-alive/connection pooling can reduce continuous connection creation.

If `TIME-WAIT` counts rise under load and fall over time while open descriptors and memory remain stable, this may be normal behavior. If you encounter source port exhaustion or resource limits, analyze the connection architecture and specific system limits rather than merely trying to delete `TIME-WAIT` state.

## 7. Example: Server with Many CLOSE-WAIT Sockets

A server receives data from clients. Clients send FIN upon completing their requests. The server ACKs FIN, but request-handling code blocks on a hung background task and never closes the socket. As many clients disconnect, server sockets accumulate in `CLOSE-WAIT`.

Investigation workflow:

1. Filter `CLOSE-WAIT` by PID to identify the owning process.
2. Check socket age and whether the count increases continuously.
3. Use logs or profiling to find which workers are handling those connections.
4. Verify every `recv()` path handles EOF and every exception path closes the socket.
5. Inspect pools, queues, and descriptors shared across workers.
6. Fix cleanup and re-measure `CLOSE-WAIT` and descriptor counts over time.

Pseudocode for a read loop that needs EOF handling and cleanup:

```python
def handle_connection(sock):
    try:
        while True:
            data = sock.recv(4096)
            if data == b"":
                # Peer has ended its sending direction.
                # Process received data and exit read loop.
                break
            process(data)
    except OSError as error:
        log_io_error(error)
    finally:
        sock.close()
```

This is a simplified example. If the protocol must send a reply after EOF, the application may need `shutdown(SHUT_WR)` or to send final data before `close()`. The key point is that every exit branch must release the socket according to protocol rules.

## 8. Diagnosing on Linux

### 8.1. Counting States with `ss`

Inspect an overview of TCP sockets:

```bash
ss -tan
```

Count the two states separately:

```bash
ss -tan state time-wait | wc -l
ss -tan state close-wait | wc -l
```

List `CLOSE-WAIT` along with owning processes:

```bash
sudo ss -tanp state close-wait
```

`ss` displays current TCP state. Line counts may include the header line depending on invocation; when comparing over time, use the exact same command and filter conditions.

### 8.2. Finding Processes Holding Sockets with `lsof`

```bash
# Find TCP sockets and associated processes
sudo lsof -nP -iTCP

# Focus on a service port, e.g., 8080
sudo lsof -nP -iTCP:8080
```

Combine PIDs from `ss` or `lsof` with process monitoring tools and application logs. To inspect specific descriptors on Linux, check `/proc/<pid>/fd` with appropriate privileges. Do not forcibly close descriptors from another process as a routine fix; fix ownership in the application.

### 8.3. Observing Trends

Run the counting command at short intervals while reproducing the issue:

```bash
watch -n 2 'ss -tan state time-wait | wc -l; ss -tan state close-wait | wc -l'
```

Compare counts against request rate, process count, open file descriptors, and when peers close. A single snapshot rarely distinguishes normal load from a leak; trends over time are far more informative.

## 9. Diagnosing on Windows

List TCP connections and states:

```powershell
Get-NetTCPConnection |
    Group-Object State |
    Sort-Object Count -Descending |
    Format-Table Name, Count
```

Filter `CLOSE-WAIT` and view PIDs:

```powershell
Get-NetTCPConnection -State CloseWait |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
```

Filter `TIME-WAIT`:

```powershell
Get-NetTCPConnection -State TimeWait |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State
```

Look up the process from a PID:

```powershell
Get-Process -Id 4240
```

Or use `netstat`:

```powershell
netstat -ano -p tcp
netstat -ano -p tcp | findstr CLOSE_WAIT
netstat -ano -p tcp | findstr TIME_WAIT
```

Replace the example PID with the actual PID. On Windows, state names in output typically show `CLOSE_WAIT` and `TIME_WAIT` with underscores.

## 10. Confirming FIN and ACK with Wireshark

Once you identify a notable connection, capture packets on the client or server and filter:

```text
tcp.flags.fin == 1
tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.stream == 0
```

Within a specific TCP stream, check:

- Which end emits FIN first.
- Whether FIN is ACKed.
- Whether the other end continues sending data after receiving FIN.
- Whether FIN from the reverse direction appears.
- Whether there are RSTs, retransmissions, or abnormal delays.

If the local host receives FIN and ACKs it while the application still holds the socket, `CLOSE-WAIT` matches the local side not closing yet. If the local host sends FIN, finishes closing, and holds `TIME-WAIT`, that is usually a normal active close.

A single-sided capture may miss part of the exchange due to packet loss, NAT, offloading, or capture placement off the path. When needed, compare captures from both ends against socket states and application logs.

## 11. Remediation Measures to Consider

### When TIME-WAIT Is High

- Identify which side actively closes and whether that behavior fits the application design.
- Consider HTTP keep-alive, connection pooling, or connection reuse if the protocol allows.
- Monitor ephemeral source ports, connection-opening errors, and kernel resources.
- Measure `TIME-WAIT` counts alongside real load before altering TCP settings.
- Consult OS documentation before considering TIME-WAIT reuse options; behavior and risks depend on version and connection context.

Do not attempt to bulk-delete `TIME-WAIT` sockets or arbitrarily lower wait durations. This state protects TCP correctness against stale segments and supports final FIN acknowledgment.

### When CLOSE-WAIT Is High

- Fix data-reading branches to handle EOF properly.
- Ensure cleanup runs on exceptions, timeouts, task cancellations, and shutdown.
- Identify and close unused socket references in pools or workers.
- Check for descriptors inherited or duplicated across processes.
- Set deadlines on workers and I/O operations to avoid holding sockets indefinitely.
- Add logging for peer close events, cleanup start, and cleanup completion.

Restarting the process can temporarily free sockets held by it, but you must fix the root cause in code or worker lifecycle so the issue does not recur.

## 12. Quick Differentiation Workflow

When seeing rising counts of closing sockets:

1. **Count by state:** separate `TIME-WAIT` and `CLOSE-WAIT`, tracking trends rather than a single moment.
2. **Identify owners:** find PIDs/processes for `CLOSE-WAIT`; remember that `TIME-WAIT` usually no longer has an application descriptor.
3. **Identify FIN direction:** use captures to determine which end closed first and whether FIN was acknowledged.
4. **Correlate with load:** compare new connections, requests/second, reused connections, and worker counts.
5. **Check resources:** monitor file descriptors/handles, memory, ephemeral source ports, and socket-open errors.
6. **Fix according to state:** optimize connection lifecycle if TIME-WAIT scales with load; fix application cleanup if CLOSE-WAIT persists.
7. **Verify after fix:** re-measure states, descriptors, latency, and error rates under the same load conditions.

## 13. Common Misconceptions

- **"Many TIME-WAIT sockets always indicate a socket leak."** TIME-WAIT is usually a valid kernel state after the application has closed the socket.
- **"CLOSE-WAIT means the peer has not closed yet."** The peer already sent FIN; the local host is waiting for the application to finish and close the remaining direction.
- **"TIME-WAIT and CLOSE-WAIT can be handled the same way."** TIME-WAIT relates to TCP protection after an active close; CLOSE-WAIT usually requires investigating application-side cleanup.
- **"Restarting the service is a long-term fix."** Restarting may temporarily release resources, but it does not fix the code path holding sockets.
- **"You can disable TIME-WAIT to free ports immediately."** Doing so can affect old-segment handling and the correctness of new connections.
- **"Any CLOSE-WAIT appearance definitely means a bug."** A socket can legitimately stay in this state briefly while the application handles EOF; inspect age and trend.

## 14. Key Takeaways

`TIME-WAIT` usually belongs to the side that actively closed the connection and is held by the kernel after the application closed its reference. It lets old segments expire from transit and allows resending ACK if the final FIN is retransmitted. High `TIME-WAIT` counts can be a normal consequence of many short-lived connections.

`CLOSE-WAIT` appears when the local host receives FIN from the peer yet the application has not closed the socket or still holds references. If this state accumulates and persists, find the PID, inspect EOF/exception/cleanup paths, and check shared descriptors. Use `ss`, `lsof`, PowerShell, Wireshark, and logs to identify root causes before adjusting TCP parameters.
