# CLOSE-WAIT and LAST-ACK

When one side of a TCP connection sends a FIN, it signals that it has finished sending data in that direction. The other side acknowledges the FIN with an ACK, yet the connection does not necessarily close immediately: the application on the FIN-receiving side can still finish reading already arrived data and continue sending data in the reverse direction. The two states representing this phase are **CLOSE-WAIT** and **LAST-ACK**.

**CLOSE-WAIT** appears after TCP receives a FIN from the other side and acknowledges that FIN. A socket in this state waits for the local application to close its sending direction. When the application closes the socket and TCP sends its own FIN, the connection transitions to **LAST-ACK**, waiting for an ACK acknowledging the final FIN. Once the ACK arrives, TCP can release the connection state.

These two states are very useful when diagnosing applications. Many long-lived CLOSE-WAIT connections usually indicate that the application fails to close the socket after the other side has stopped sending. Prolonged LAST-ACK may indicate that the final FIN has not been acknowledged due to packet loss, return-path issues, or the other side no longer responding.

In the NETWORK_PROTOCOL_TCP_UDP module, this lesson connects TCP states to socket behavior, application lifecycle, and packet traces. After this lesson, you will be able to explain the state transitions, distinguish CLOSE-WAIT from FIN-WAIT-2 and TIME-WAIT, find why sockets are held for a long time, and use system tools to investigate.

## 1. TCP Closes Each Stream Direction Independently

TCP is a full-duplex protocol: each side has an independent send direction and receive direction. FIN only closes the sending direction of the side emitting FIN. After receiving FIN, the other side acknowledges that it received the end-of-send notification; it can still send data until it sends its own FIN.

A normal connection close typically involves four control segments:

~~~text
Client                                          Server
  |                                               |
  |  FIN                                          |
  |---------------------------------------------->|
  |  ACK                                          |
  |<----------------------------------------------|
  |                                               |
  |  (server may continue sending data)           |
  |                                               |
  |  FIN                                          |
  |<----------------------------------------------|
  |  ACK                                          |
  |---------------------------------------------->|
  |                                               |
  |             TCP close completed               |
~~~

Actual ordering may vary in timing, and ACK flags may be combined with FIN in a single segment. The diagram illustrates the common case where the client actively closes first and the server sends remaining data before closing its direction.

Important states in this process:

- **ESTABLISHED:** handshake complete; both sides can send and receive data.
- **FIN-WAIT-1:** the active-closing side has sent FIN and is waiting for ACK.
- **FIN-WAIT-2:** the active-closing side's FIN has been ACKed; it waits for FIN from the other side.
- **CLOSE-WAIT:** the FIN-receiving side has ACKed the FIN and is waiting for the local application to close the socket.
- **LAST-ACK:** the side that was in CLOSE-WAIT sends its own FIN and waits for the final ACK.
- **TIME-WAIT:** the side receiving the final FIN has ACKed it and holds state for a period to handle delayed segments and protect new connections reusing the same endpoints.
- **CLOSED:** no TCP connection state remains.

## 2. CLOSE-WAIT Begins Upon Receiving FIN

Suppose the client actively closes the connection. The server receives FIN from the client, sends ACK, and transitions the connection socket to CLOSE-WAIT:

~~~text
Client                                          Server
  |                                               |
  |  FIN                                          |
  |---------------------------------------------->|
  |                                               | CLOSE-WAIT
  |  ACK                                          |
  |<----------------------------------------------|
  |                                               |
  |                  (waiting for app)            |
~~~

On the server side, TCP has received notification that the client will send no more data. When the application calls recv/read, it can still read bytes already in the receive buffer. After reading all data before FIN, the next read normally returns 0 bytes (EOF), indicating that the other side closed its sending direction in an orderly way.

EOF does not automatically close the socket on the server side. The application must still decide when to end the session and call `close()` or `shutdown()` appropriately. While in CLOSE-WAIT, the server can still send data to the client because the server's sending direction has not been closed.

Therefore, CLOSE-WAIT is not a protocol error by itself. It is a valid state while the application handles the other side closing its sending direction. A connection can briefly remain in CLOSE-WAIT without any issue.

### Why Can CLOSE-WAIT Persist for a Long Time?

If the application does not close the socket, TCP cannot guess on its own that the application is finished. Common causes include:

- EOF-handling code does not call `close()` or fails to release the socket object.
- An error branch or exception skips the cleanup block.
- The application waits for a background task, callback, or thread to finish, and that task is stuck.
- The socket is held by multiple references; another file descriptor or handle remains open.
- A connection pool or network library fails to return the socket to a properly closed state.
- The application intentionally continues sending data after receiving EOF and never completes the session.

A few brief CLOSE-WAIT sockets are normal. What warrants attention is an increasing count or sockets lingering longer than the application's request lifecycle.

## 3. LAST-ACK Begins When the Application Closes the Socket

After the server-side application finishes processing data and closes the socket, TCP sends FIN to close the remaining sending direction. Because the server previously received FIN from the client, the socket transitions from CLOSE-WAIT to LAST-ACK:

~~~text
Client                                          Server
  |                                               |
  |  FIN                                          |
  |---------------------------------------------->|
  |                                               | CLOSE-WAIT
  |  ACK                                          |
  |<----------------------------------------------|
  |                                               |
  |  (server app processes data and closes)       |
  |                                               |
  |  FIN                                          |
  |<----------------------------------------------| LAST-ACK
  |  ACK                                          |
  |---------------------------------------------->|
  |                                               | CLOSED
~~~

In LAST-ACK, the server has sent FIN but has not yet received an ACK for that FIN. When a valid ACK arrives, TCP transitions the connection to CLOSED and frees the corresponding state.

LAST-ACK is usually short-lived. If it persists, check whether FIN is being retransmitted and whether ACK returns. Some causes:

- FIN is lost on the path from server to client.
- The client's ACK is lost on the return path.
- The client shut down or lost connectivity before receiving FIN.
- A firewall, NAT, or middlebox drops FIN/ACK.
- Asymmetric routing prevents reply packets from reaching the FIN sender.

TCP can retransmit FIN when unacknowledged. Timing and retransmission count depend on the TCP stack and system configuration; you should not infer a fixed timeout for all operating systems.

## 4. Comparing CLOSE-WAIT, LAST-ACK, and Easily Confused States

| State | Which FIN Has Been Received/Sent? | What Is TCP Waiting For? | Which Side Is Usually in This State? |
|---|---|---|---|
| CLOSE-WAIT | Received peer FIN, ACKed it; application has not sent local FIN | Local application to close socket/sending direction | Side that receives FIN first |
| LAST-ACK | Received peer FIN and sent local FIN | ACK acknowledging local FIN | Side that sends the second FIN |
| FIN-WAIT-1 | Sent local FIN | ACK for FIN and/or FIN from peer | Side actively closing first |
| FIN-WAIT-2 | Local FIN has been ACKed | FIN from peer | Side actively closing first |
| TIME-WAIT | Received final FIN and sent ACK | TIME-WAIT expiration to handle delayed segments | Side receiving the final FIN |

The easiest pair to confuse is CLOSE-WAIT and FIN-WAIT-2:

- CLOSE-WAIT means **FIN was received from the peer** and the local application has not closed yet.
- FIN-WAIT-2 means **own FIN was sent and ACK was received**, while the peer has not yet sent FIN.

TIME-WAIT is also different from LAST-ACK. In TIME-WAIT, the side holding the state has already sent ACK for the final FIN and is waiting for the protective timer to expire. In LAST-ACK, that side is waiting for ACK for the FIN it just sent itself.

## 5. Half-Close and Socket APIs

Half-close is closing one sending direction while keeping the remaining direction active. It allows one side to signal that it has finished sending a request while still continuing to receive the response.

For example, a client sends the full request body and then calls `shutdown(SHUT_WR)`. The OS sends FIN in the client-to-server direction. The server reads until EOF, processes the request, and can still send a response back to the client. Once the server finishes, the server closes its own sending direction.

~~~text
Client                                          Server
  |                                               |
  |  Send request                                 |
  |---------------------------------------------->|
  |  shutdown(SHUT_WR) -> FIN                     |
  |---------------------------------------------->|
  |                                               | read until EOF
  |                                               | process request
  |  Response                                     |
  |<----------------------------------------------|
  |  FIN                                          |
  |<----------------------------------------------|
  |  ACK                                          |
  |---------------------------------------------->|
~~~

Common APIs:

- POSIX `shutdown(fd, SHUT_WR)`: stops sending data over the socket while still allowing receiving data.
- POSIX `shutdown(fd, SHUT_RD)`: stops receiving data; exact behavior varies by OS.
- POSIX `shutdown(fd, SHUT_RDWR)`: stops both directions at the socket level.
- `close(fd)`: releases a file descriptor. If another descriptor references the same socket, the socket may not be fully closed until the last reference is released.
- Windows Winsock provides `shutdown(socket, SD_SEND)`, `SD_RECEIVE`, and `SD_BOTH`; `closesocket()` releases the socket handle.

Do not equate `close()` with FIN definitely being emitted immediately. Behavior also depends on queued data, linger options, remaining references, and socket state. If an orderly close protocol is required, the application must handle data and EOF explicitly and then close the socket properly.

## 6. Why Do Many CLOSE-WAIT Connections Often Point to an Application Bug?

TCP has already done its part upon receiving FIN and sending ACK. From that point on, transitioning to LAST-ACK depends on the local application closing the socket. If the application forgets the socket, the connection can remain in CLOSE-WAIT for a very long time.

Some consequences:

- File descriptors/handles remain held, potentially exhausting resources as connection counts grow.
- Memory allocated for sockets and connection-tracking structures continues to be consumed.
- Connection pools or session limits may become occupied.
- Operators see many CLOSE-WAIT connections even though the peer already closed its sending direction.
- New requests may fail indirectly when the application runs out of resources.

Look at the trend over time rather than a single snapshot. If CLOSE-WAIT counts rise steadily, inspect socket lifecycles and EOF-handling paths in the application. If counts stay steady and low, those may just be sessions normally being processed by the application.

Prolonged LAST-ACK is investigated differently. The application already closed the socket and TCP already sent FIN; the problem may lie in lost FIN or ACK, a dead peer, or network packet filtering. Cross-check packet captures and states at both ends.

## 7. Inspecting States on Linux

The `ss` command lets you filter sockets by state:

~~~bash
# Count CLOSE-WAIT sockets
ss -tan state close-wait | wc -l

# View CLOSE-WAIT sockets with owning process
sudo ss -tanp state close-wait

# View LAST-ACK sockets
sudo ss -tanp state last-ack

# View TCP states and process info
sudo ss -tanp
~~~

A simple line count may include the header line; for exact counts, strip the first line or use an appropriate statistics tool. Inspect the Local Address:Port, Peer Address:Port, duration, and process columns if you have privileges.

You can use `lsof` to inspect file descriptors of a process:

~~~bash
# List TCP sockets for process with PID 1234
sudo lsof -nP -a -p 1234 -iTCP
~~~

If you see many CLOSE-WAIT sockets belonging to the same process, check application logs and code paths handling EOF/cleanup. If you see LAST-ACK, capture packets to see whether FIN is retransmitted and whether ACK returns.

## 8. Inspecting States on Windows

PowerShell can filter TCP connections by state:

~~~powershell
# View sockets in CLOSE-WAIT
Get-NetTCPConnection -State CloseWait |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

# View sockets in LAST-ACK
Get-NetTCPConnection -State LastAck |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

# Look up process by PID
Get-Process -Id 1234
~~~

If a Windows version or NetTCPIP module does not accept state names in the `-State` parameter, fetch the list and filter the property:

~~~powershell
Get-NetTCPConnection |
  Where-Object { $_.State -in @('CloseWait', 'LastAck') } |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
~~~

Another approach is to use:

~~~powershell
netstat -ano
~~~

In the State column, look for CLOSE_WAIT or LAST_ACK; the PID column shows the process owning the endpoint. Use Task Manager or `Get-Process` to look up the PID. The current state table is only a point-in-time snapshot, so repeat measurements to identify upward or downward trends.

## 9. Analyzing FIN and ACK in Wireshark

When investigating a socket held for a long time, capture packets on both ends if possible. Useful display filters:

~~~text
# FIN
tcp.flags.fin == 1

# ACK
tcp.flags.ack == 1

# Segments with FIN or RST
tcp.flags.fin == 1 || tcp.flags.reset == 1

# Retransmissions identified by Wireshark
tcp.analysis.retransmission
~~~

To read a normal close leading to CLOSE-WAIT and then LAST-ACK:

1. Find the FIN sent first by the peer.
2. Confirm the receiving side sent an ACK for that FIN.
3. Observe any remaining application data (if present) and the time before the second FIN appears.
4. Find the FIN from the side in CLOSE-WAIT; that signals the local application closed its sending direction.
5. Confirm the ACK for the second FIN returns; once a valid ACK is received, the side sending the final FIN can leave LAST-ACK.

If you see the first FIN and ACK without a second FIN for a long time, inspect the application on the FIN-receiving side. If the second FIN is retransmitted without an ACK, inspect the return path and peer state.

Wireshark can label FINs or retransmissions, but it does not always know OS socket states. Combining packet captures with `ss`, `Get-NetTCPConnection`, and application logs provides a fuller picture.

## 10. Practical Diagnostic Workflow

Suppose a server has thousands of CLOSE-WAIT connections and users report the service is starting to reject new connections. You can investigate in order:

1. **Measure state:** count CLOSE-WAIT over time, grouped by local port and PID.
2. **Find top process:** identify which application owns most of the sockets; check file descriptor/handle counts and resources.
3. **Check logs:** look for EOF read errors, exceptions, processing timeouts, hung background tasks, or skipped cleanup branches.
4. **Inspect socket lifecycle:** verify every code path closes the socket on EOF, errors, and task cancellation; check for duplicated descriptors/handles or sockets retained in pools.
5. **Capture a sample session:** confirm the peer sent FIN and the server ACKed it; check whether the server sends FIN after the application finishes.
6. **Fix and observe:** after fixing cleanup logic, monitor whether CLOSE-WAIT counts drop and resources are freed.

For prolonged LAST-ACK:

1. Identify the endpoint that sent the final FIN and when it was sent.
2. Check whether FIN is being retransmitted.
3. Capture packets on the peer side to determine whether FIN arrives.
4. Check whether ACK is sent by the peer and returns to the original endpoint.
5. Check firewalls, NAT, routes, and middleboxes in both directions.

### State Reading Example

A server records:

~~~text
State       Local Address:Port       Peer Address:Port
CLOSE-WAIT  10.0.0.5:8080            10.0.0.8:51422
CLOSE-WAIT  10.0.0.5:8080            10.0.0.9:51423
LAST-ACK    10.0.0.5:8080            10.0.0.10:51424
~~~

The two CLOSE-WAIT sockets indicate that two peers sent FIN and the server acknowledged them, yet the server application has not finished closing those sockets. The LAST-ACK socket indicates the server sent its own FIN and is waiting for ACK from the peer. You cannot determine the root cause from this table alone; look up the PID, socket age, and packet captures.

## 11. Common Misconceptions

- **CLOSE-WAIT does not mean the peer is waiting for the server to send data.** It means the server received FIN and is waiting for the local application to close the socket.
- **LAST-ACK is not TIME-WAIT.** LAST-ACK waits for the ACK to its own FIN; TIME-WAIT holds state after ACKing the final FIN.
- **Prolonged CLOSE-WAIT usually points to the application.** TCP already ACKed FIN; the application must release the socket to proceed.
- **Prolonged LAST-ACK usually requires checking the network path and peer.** The final FIN may be lost or ACK may not return.
- **FIN does not close both directions immediately.** FIN only closes the sending direction of the FIN sender; the reverse direction may still carry data.
- **A TCP ACK does not prove the application processed data.** It confirms data reached the TCP stack at the receiving end.
- **A single state snapshot is not enough to confirm a socket leak.** You must track count and age by PID over time.

## Self-Check

1. A server receives FIN from a client and sends ACK. The server application has not called `close()`. What state is the socket in, and why?
2. The server application closes the socket after receiving FIN from the client, and TCP sends the server's FIN. Which state does the socket transition to, and what is it waiting for?
3. How does CLOSE-WAIT differ from FIN-WAIT-2 in terms of which FIN has been sent/received?
4. A server has CLOSE-WAIT counts growing over time. Which parts of the application should you inspect?
5. A socket is in LAST-ACK and FIN is retransmitted without an ACK returning. Which network components should be checked?

**Answer Hints:** (1) CLOSE-WAIT; TCP received and ACKed FIN and is waiting for the local application to close its sending direction. (2) LAST-ACK; waiting for an ACK acknowledging the FIN sent by the server. (3) CLOSE-WAIT received FIN from the peer but has not sent a local FIN; FIN-WAIT-2 sent a local FIN and received an ACK, and is waiting for FIN from the peer. (4) EOF-handling paths, `close()`/`shutdown()`, exception/cleanup branches, background tasks, pools, and file descriptor/handle references. (5) Check the return path, firewalls, NAT, asymmetric routing, and peer state.
