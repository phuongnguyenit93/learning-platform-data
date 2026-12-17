# Resource Cleanup on Application Errors or Process Termination

A TCP connection can remain in the operating system even when an application encounters an error or a process has terminated. When an application closes a socket properly, the operating system releases the process's resources and performs the appropriate TCP closing procedure. If an application crashes, is forcibly killed, or the machine loses power, termination can occur abruptly; the peer may detect the failure only after a timeout or upon receiving an RST packet.

To handle connections reliably, you must distinguish a socket's lifecycle in the application from the TCP connection state in the kernel. The application is responsible for ending the protocol session, closing all references to the socket, and releasing associated resources. The kernel manages FIN, ACK, retransmissions, and remaining TCP states after the application closes the socket.

After this lesson, you can:

- Distinguish orderly socket close, abrupt close, and disconnection caused by host or network outage.
- Explain `close`, `shutdown`, FIN, RST, and the role of `SO_LINGER`.
- Describe what happens to sockets when a process exits or crashes.
- Recognize referenced sockets, `CLOSE_WAIT`, `FIN_WAIT_2`, and `TIME_WAIT`.
- Design safe cleanup when an application encounters errors, timeouts, or cancellation.
- Use `ss`, `lsof`, `netstat`, and PowerShell to find retained sockets or unreleased resources.

## 1. Two Lifecycles to Distinguish

A TCP socket has two perspectives:

- **Process resource:** the socket is referenced by the application via a file descriptor on Unix-like systems or a socket handle on Windows. The application must close these references when they are no longer used.
- **TCP state in the kernel:** the kernel manages the connection, sequence numbers, pending data, FIN/ACK, retransmissions, and closing states. This state can persist for some time after the application calls `close`.

Therefore, "the application closed the socket" does not mean "all TCP state disappears immediately." For example, the active closer usually goes through `TIME_WAIT` after completing the FIN exchange. This is a valid TCP state to handle old segments and support final FIN retransmissions; it does not automatically prove a file descriptor leak.

```text
Application                      Operating System / TCP
   |                                     |
   | close(socket)                       |
   |------------------------------------>|
   |                                     | Close application's reference
   |                                     | Send FIN or terminate per error
   |                                     | Maintain required TCP state
   |                                     | Complete FIN/ACK and TIME_WAIT if applicable
```

## 2. Orderly Connection Close: FIN and ACK

Under normal circumstances, the application finishes communicating, sends final data if needed, and closes the socket. TCP performs per-direction closing. One endpoint sends `FIN` to announce it has no more bytes to send in that direction. The peer acknowledges with `ACK`; the peer can still send data in the opposite direction until it closes its own sending direction.

For example, a client finishes sending a request and calls `shutdown(SHUT_WR)` or closes the socket. The server receives FIN, reads all arrived data, and can send a final response before closing its sending direction.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: FIN (client sends no more)
    S->>C: ACK
    Note over S: Server can still send response
    S->>C: Final response data
    S->>C: FIN (server sends no more)
    C->>S: ACK
    Note over C,S: Both TCP directions closed
```

This is why TCP supports **half-close**: one side can end its sending direction while continuing to receive. FIN does not mean the entire bidirectional connection disappears immediately.

## 3. How Do `shutdown()` and `close()` Differ?

The two calls serve different purposes across common socket APIs:

| Call | Primary Effect |
|---|---|
| `shutdown(SHUT_WR)` | Stops sending data on the sending direction; TCP emits FIN after queued data according to stack rules. The socket can still receive data. |
| `shutdown(SHUT_RD)` | Stops receiving data on the application side; behavior for subsequent incoming data depends on the OS and API. |
| `shutdown(SHUT_RDWR)` | Disables both communication directions on the socket. |
| `close()` / `closesocket()` | Closes one process file descriptor or socket handle reference. When the last reference is closed, the kernel frees the application socket and handles the TCP connection per current state. |

If the application protocol requires receiving a response after finishing sending a request, `shutdown(SHUT_WR)` is often useful: the client signals the end of outgoing data while still reading until EOF or until receiving the full response. Calling `close()` alone immediately after sending can leave the application with no way to read the response.

Python example illustrating a client sending a request, ending its sending direction, and reading the response:

```python
import socket


def request(host, port, payload):
    with socket.create_connection((host, port), timeout=5) as sock:
        sock.settimeout(5)
        sock.sendall(payload)
        sock.shutdown(socket.SHUT_WR)

        chunks = []
        while True:
            data = sock.recv(4096)
            if not data:
                break
            chunks.append(data)

        return b"".join(chunks)
```

The example assumes the server protocol replies after receiving EOF from the client. Other protocols may need a message terminator or length field instead of half-close. A timeout is set so the application does not wait indefinitely if the peer does not respond.

## 4. What Happens When an Application Calls `close()`?

When an application calls `close()` on a TCP socket, the kernel closes the process's reference. If this is the last reference and the connection is active, the kernel usually performs an orderly close: queued data may continue being sent, and then FIN is emitted per TCP stack rules. A peer receiving FIN sees EOF once it reads all arrived data.

However, remember:

- Success from `close()` does not prove the peer received the final data.
- Nor does it prove the peer application read or processed the data.
- Data sitting in the send buffer may not have reached the destination when the application closed its reference.
- Errors occurring during transmission or closing can prevent some data from being delivered.

If business results matter, the application needs a protocol-layer response or business confirmation. Successful `send()` or `close()` calls should not be treated as proof that the transaction completed on the remote side.

## 5. Abrupt Close: RST and `SO_LINGER`

`RST` (reset) signals that the connection is reset rather than terminated via the normal FIN sequence. The peer typically receives a connection-reset error while reading or writing. RST can appear in many situations, such as a connection lacking a matching state, an application actively aborting, or a network device generating a reset.

A common way to request an abortive TCP close in some APIs is setting `SO_LINGER` with `l_onoff` enabled and `l_linger` set to 0 before closing. The stack then typically sends RST and discards unsent data instead of waiting for an orderly close. Exact syntax and details can vary by operating system.

POSIX-style C example:

```c
struct linger option;
option.l_onoff = 1;
option.l_linger = 0;
setsockopt(fd, SOL_SOCKET, SO_LINGER, &option, sizeof(option));
close(fd);
```

Abortive close can be useful when an application needs to immediately cancel a failed connection or does not want the peer to keep using an invalid session. But if used improperly, it can lose data waiting to be sent and prevent the peer from receiving the expected protocol termination. This mode should not be enabled as the default for all sockets.

If `SO_LINGER` is enabled with a positive timeout, waiting behavior during close and when the call returns depend on the platform. The application still needs an overall timeout and must not assume the peer processed data just because the close call waited.

## 6. When a Process Exits or Crashes

### 6.1. Normal Process Exit

When a process terminates, the operating system reclaims remaining file descriptors or socket handles belonging to the process. If the socket has no other references, the kernel handles TCP closing. This prevents sockets from persisting indefinitely just because an application exited.

However, process termination does not replace application-layer session closing. If the application needs to send a "done" message, flush data, record transaction status, or notify the peer of an error, it must do so before exiting in controlled cleanup.

### 6.2. Process Crash or Forced Termination

When a process crashes, is killed, or the runtime stops abruptly, application cleanup code such as `finally`, destructors, or session-close callbacks may not run. The operating system still reclaims the process's handles upon exit, but the application has no opportunity to finish the protocol or write final logs.

If the kernel is still running and able to process sockets, the peer may receive FIN or RST depending on socket state, unread data, linger configuration, and TCP stack behavior. If the machine loses power, suffers a kernel panic, or the network path disappears, there is no guarantee FIN/RST is sent; the peer may only detect it via retransmission timeout, keepalive, or application-layer timeout.

Therefore, three cases must be distinguished:

| Event | What the Peer May Observe | Consequence |
|---|---|---|
| Application closes socket gracefully | Usually receives FIN and EOF after reading all data | Peer can complete the protocol session |
| Process is stopped while kernel remains active | May receive FIN or RST depending on state and configuration | Session may end without a final business message |
| Machine or network path fails abruptly | Not guaranteed to receive FIN/RST | Peer may wait for retransmission, keepalive, or timeout |

### 6.3. Shared or Duplicated Sockets

On Unix-like systems, file descriptors can be duplicated with `dup()` or inherited across `fork()`. Multiple descriptors can reference the same kernel socket. Closing one descriptor does not necessarily close the socket if another descriptor still holds a reference.

This commonly causes confusion in multi-process applications: the parent process closes the socket, yet a child process still holds a copy, so FIN is not sent and the peer continues seeing the connection open. You must identify which process owns each reference and close unused copies across all execution branches.

In multithreaded applications, one thread terminating does not mean the whole process terminates. The socket may still be used by another thread or component. Socket ownership must be managed clearly to avoid closing prematurely or holding sockets too long.

## 7. Common TCP States During Cleanup

After closing, a socket can pass through several TCP states. These states help identify which end closed and which end still holds resources:

| State | Operational Meaning |
|---|---|
| `ESTABLISHED` | Connection is active; both directions can transmit data |
| `FIN-WAIT-1` | Endpoint sent FIN and is waiting for ACK or FIN from peer |
| `FIN-WAIT-2` | Local endpoint's FIN was acknowledged; waiting for peer to end remaining sending direction |
| `CLOSE-WAIT` | Received FIN from peer; local application has not closed its sending direction/socket |
| `LAST-ACK` | Endpoint sent FIN after receiving peer's FIN and is waiting for final ACK |
| `TIME-WAIT` | Endpoint waits for the defined duration to handle old segments and FIN retransmissions |
| `CLOSED` | No active TCP connection state remains |

Typical closing flow when the client actively closes:

```mermaid
stateDiagram-v2
    [*] --> ESTABLISHED
    ESTABLISHED --> FIN_WAIT_1: send FIN
    FIN_WAIT_1 --> FIN_WAIT_2: receive ACK
    FIN_WAIT_2 --> TIME_WAIT: receive FIN and send ACK
    TIME_WAIT --> [*]: wait duration expires
```

On the peer side, upon receiving FIN, it typically transitions to `CLOSE-WAIT`. If the peer application does not close the socket, the `CLOSE-WAIT` state can persist for a long time. This is usually a sign that the application did not handle EOF or has a missing cleanup code path.

`TIME_WAIT` is usually a normal state on the active closer side. A large number of `TIME_WAIT` sockets may reflect many short-lived connections being created and closed continuously; examine connection creation rate and pooling architecture before concluding there is a leak.

## 8. Designing Safe Cleanup in Applications

A good cleanup flow must work across success, I/O errors, timeouts, or task cancellation. Some principles:

1. **Define socket ownership:** specify which component creates the socket and which component must close it. Avoid multiple places closing it or no place taking responsibility.
2. **Close on every path:** use `try/finally`, context managers, RAII, or equivalent mechanisms to guarantee the socket closes on function exit.
3. **Set timeouts:** bound connect, send, receive, and close wait times so an unresponsive peer does not hold resources indefinitely.
4. **Complete the protocol before closing:** send termination messages or receive final responses if required by the protocol.
5. **Use half-close when appropriate:** end the sending direction with `shutdown(SHUT_WR)` while continuing to read the response.
6. **Close all duplicate references:** check descriptors that were duplicated, inherited, or passed to other workers.
7. **Do not rely on destructors to guarantee close timing:** garbage collection or finalizers can run late or not run under certain termination types.
8. **Log the cause:** distinguish peer close, timeout, reset, local error, and intentional shutdown.

Python example using a context manager:

```python
import socket


def read_message(host, port):
    with socket.create_connection((host, port), timeout=3) as sock:
        sock.settimeout(3)
        sock.sendall(b"STATUS?\n")
        return sock.recv(4096)
```

The `with` block ensures the socket is closed when the function returns or raises an exception. In a real application, explicit framing, a loop to read the full message, and protocol-appropriate shutdown rules are required; the example above only illustrates socket lifecycle management.

### 8.1. Service Shutdown

When a service needs a controlled stop, it should have a shutdown procedure:

- Stop accepting new connections or stop placing new connections into the processing queue.
- Signal workers to stop taking new work.
- Finish or cancel in-flight work according to a deadline.
- Send final responses or session-close messages if required by the protocol.
- Close sockets and associated resources.
- Wait for workers to finish within a time limit, then force-stop if needed.

A process manager can send signals asking the service to stop gracefully before forcing termination. Applications should handle shutdown signals to release sockets and resources properly. Do not assume that every type of kill or crash allows cleanup to run.

## 9. Keepalive and Timeouts When a Peer Disappears

If a peer loses power or the network link breaks, the TCP connection can still appear as `ESTABLISHED` for a period of time. There is no immediate FIN/RST because neither endpoint can send a close notice.

TCP keepalive can send probes on an idle connection to check if the peer still responds. However, default keepalive timers on many systems wait quite a long time; it does not always meet an application's business timeout requirements.

Applications should consider:

- Per-operation read/write timeouts.
- An overall deadline for a request or session.
- Application-layer heartbeats when an unresponsive peer must be detected within a short time.
- TCP keepalive or TCP user timeout options if supported by the platform and appropriate.
- Canceling work and closing the socket once the deadline expires.

Application heartbeats require an appropriate interval, timeout, and load policy. They detect an unresponsive peer at the application level, but do not replace business confirmation and do not guarantee the network stays available.

## 10. Diagnosing Retained or Improperly Closed Sockets

### 10.1. Linux: `ss` and `lsof`

List TCP sockets by state:

```bash
# All TCP sockets, numeric display with process info
sudo ss -tanp

# Sockets in CLOSE-WAIT
sudo ss -tanp state close-wait

# Sockets in FIN-WAIT-2
sudo ss -tanp state fin-wait-2

# Sockets in TIME-WAIT
ss -tan state time-wait
```

Find file descriptors associated with a port:

```bash
sudo lsof -nP -iTCP:8080
```

If many `CLOSE-WAIT` sockets belong to the same process and persist for a long time, check whether EOF/error handling branches close the socket. If a socket remains held even after the main process called close, check for inherited or duplicated descriptors.

### 10.2. Windows: `netstat` and PowerShell

```powershell
# List TCP connections and PIDs
netstat -ano -p tcp

# Filter connections in CLOSE_WAIT
Get-NetTCPConnection -State CloseWait |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

# View connections in TIME_WAIT
Get-NetTCPConnection -State TimeWait

# Look up process from PID
Get-Process -Id 4240
```

Replace the example PID with an actual PID from the output. Prolonged `CLOSE_WAIT` typically warrants checking the application owning the socket; `TIME_WAIT` can be a normal result of many short-lived connections.

### 10.3. Capturing FIN and RST with Wireshark

Useful display filters:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.flags.ack == 1
tcp.analysis.retransmission
tcp.stream == 0
```

Follow packets by TCP stream and examine the FIN/ACK/RST order. If the peer sent FIN while the local machine remains in `CLOSE-WAIT`, the local application may not have closed the socket. If RST appears, check the source address and timestamp to determine whether the reset came from an endpoint or an intermediate device.

A capture on one side may miss packets in the other direction or be affected by offloading. When precision is needed, compare captures at both ends together with application logs and socket states.

## 11. Real-World Scenarios

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Many prolonged `CLOSE-WAIT` sockets | Application received FIN but did not close socket | Check code paths handling EOF, exceptions, and socket ownership |
| Many `TIME-WAIT` sockets after load burst | Many short-lived connections closed normally | Check connection creation rate, connection pooling, and active closer side |
| Peer reports connection reset | RST from endpoint or intermediate device | Capture packets on both sides, check `SO_LINGER`, unread data, and logs |
| Connection remains `ESTABLISHED` after peer loses power | No FIN/RST reached the remaining end | Check timeouts, keepalive, and application heartbeats |
| Socket does not close even after parent process exits | A child process or another descriptor still holds a reference | Check child processes and inherited/duplicated descriptors |
| File descriptor or socket handle exhaustion error | Application holds sockets or resources too long | Monitor descriptor/handle count, locate sockets by PID, and check cleanup |

Several issues can occur simultaneously. For example, an application fails to read sockets, leading to `CLOSE-WAIT` after peers close; meanwhile, new connections continue opening and increase descriptor count. Identify the process owning the sockets and their lifetimes before changing system limits.

## 12. Common Misconceptions

- **"When a process exits, TCP disappears immediately."** The kernel may still need to complete FIN/ACK or retain `TIME_WAIT` after application references are closed.
- **"A successful `close()` means the peer received the data."** It only closes the local reference; it does not confirm the peer received or processed the data.
- **"FIN closes both directions."** FIN terminates the sender's transmission direction; the peer can still send data in the opposite direction.
- **"RST is the same as FIN."** FIN is an orderly close; RST resets the connection and can cause pending data to be lost.
- **"Every `TIME_WAIT` is a socket leak."** `TIME_WAIT` is usually a valid TCP state after an active close.
- **"`CLOSE-WAIT` happens because the peer did not close."** `CLOSE-WAIT` indicates FIN was received from the peer; the local side has not closed its own socket yet.
- **"Once one descriptor is closed, the socket definitely has no remaining references."** Another descriptor can reference the same socket, such as after `dup()` or `fork()`.
- **"Keepalive detects every failure immediately."** Detection time depends on configuration; application timeouts and heartbeats may be necessary for business requirements.

## 13. Takeaways

Applications must close sockets on every execution path and complete the protocol before terminating when business data guarantees are required. `shutdown(SHUT_WR)` allows ending the sending direction while still reading responses; `close()` releases the application reference, while the kernel may continue managing FIN/ACK and TCP states. Abortive close or RST can lose undelivered data.

When a process exits, the OS reclaims the process's handles, but sockets can still be referenced by another process or retain TCP state in the kernel. Prolonged `CLOSE-WAIT` usually points to the application not closing after the peer sent FIN; `TIME_WAIT` is usually a normal closing state. Use socket states, captures, and logs to identify the root cause before tuning timeouts or resource limits.
