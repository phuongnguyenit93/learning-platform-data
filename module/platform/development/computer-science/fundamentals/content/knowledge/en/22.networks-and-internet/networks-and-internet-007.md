# Sockets, Connections, and Inter-Process Communication

> **Chapter:** Networks and the Internet  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, data representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs run on operating systems, networks, databases, and real-world systems.

One program reading keyboard input and another saving records into a database often need to talk to each other. Running as **two separate processes**, they cannot read or mutate each other's private local variables directly. The operating system provides **inter-process communication (IPC)** and networking interfaces so separate processes exchange data cleanly under controlled rules.

One of the foundational abstractions is the **socket**. A socket lets a program create a **communication endpoint** and send or receive bytes. Depending on **address family**, **socket type**, protocol, and OS platform, two processes can talk on the same machine, across a LAN, or across the Internet.

~~~mermaid
flowchart LR
    subgraph A["Machine A"]
        PA["Client process"]
        SA["Client socket"]
        PA <--> SA
    end
    subgraph K["OS + Network Infrastructure"]
        X["TCP/IP stack, routing, buffers"]
    end
    subgraph B["Machine B"]
        SB["Server socket"]
        PB["Server process"]
        SB <--> PB
    end
    SA <--> X
    X <--> SB
~~~

Familiar examples include browsers talking to web servers, apps talking to PostgreSQL, one local process sending events to another over `localhost`, or a service accepting thousands of concurrent clients. Underneath them lie the same core engineering questions: **what is the destination address, how is data split, how does the receiver detect message completion, when can connections drop, and how do we serve multiple peers without corrupting data?**

This lesson focuses on **TCP/UDP sockets on mainstream operating systems**, with notes on **Unix domain sockets (`AF_UNIX`)**, differences between **POSIX** and **Windows**, and links to systems programming, algorithms, data structures, correctness, and distributed systems. Commands and snippets are **illustrative examples**—no live server, client, or packet was executed while authoring this text.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain why **two processes** need IPC or network mechanisms rather than directly accessing each other's memory.
2. Distinguish **socket**, **file descriptor/handle**, **endpoint**, **IP address**, **port**, **process**, and **connection**.
3. Distinguish common address families such as **`AF_INET`, `AF_INET6`, and `AF_UNIX`**, alongside **`SOCK_STREAM`/TCP** and **`SOCK_DGRAM`/UDP**.
4. Describe the TCP server lifecycle (**`socket -> bind -> listen -> accept`**) and client lifecycle (**`socket -> connect -> send/recv -> close`**).
5. Distinguish a **listening socket** from sockets returned by **`accept`**, and explain how a server handles multiple clients.
6. Understand that TCP transfers an **ordered byte stream** without preserving app message boundaries, and implement a **framing** strategy.
7. Write and interpret Python loopback send/receive code handling **partial send, partial recv, EOF, timeouts, and connection errors**.
8. Contrast UDP and TCP across **datagrams, addressing, reliability, ordering, and size bounds**.
9. Identify local-machine IPC mechanisms such as **Unix domain sockets, pipes, and shared memory**, along with their trade-offs.
10. Analyze **blocking/nonblocking I/O, multiplexing, threads, async I/O, flow control, and backpressure**.
11. Explain **`shutdown`, half-close, `TIME_WAIT`**, closing sockets cleanly, and the gap between **bytes sent** and **business commit completed**.
12. Define boundaries among **DNS, NAT, firewalls, TLS, and authentication**, never assuming TCP sockets encrypt payloads or verify peer identity.
13. Design two-process communication with **explicit protocols, size limits, synchronization, timeouts, error handling, and tests**.

## 2. Two Processes Communicating: From Private Memory to IPC

### 2.1. A Process Is More Than a Running Function

A **process** is an execution unit managed by the operating system. On modern virtual-memory OSes, each normal process owns a **private virtual address space**. Two processes can both have variables named `counter`, yet they refer to completely separate memory locations by default.

~~~text
Process A                         Process B
┌────────────────────────┐       ┌────────────────────────┐
│ counter = 10           │       │ counter = 10           │
│ heap / stack / threads │       │ heap / stack / threads │
└────────────────────────┘       └────────────────────────┘
          │                                │
          └────── IPC / socket / OS ──────┘
~~~

Conceptually, page sharing, copy-on-write, and explicit shared mappings depend on OS primitives. At the application level, **two processes cannot dereference pointers into each other's private memory**; they must communicate through explicit authorized interfaces.

### 2.2. Ways Processes Communicate

| Mechanism | Simple Mental Model | Good Fit When |
| --- | --- | --- |
| Pipe / anonymous pipe | Unidirectional kernel byte stream | Shell pipelines, parent–child streams |
| Named pipe / FIFO | Named byte channel in OS namespace | Two local processes exchanging simple byte streams |
| Unix domain socket | Local socket endpoint inside one OS | Local client–server (stream/datagram), filesystem permissions, FD passing |
| TCP socket | Ordered bidirectional byte stream via TCP/IP | Local or networked client–server |
| UDP socket | Sending/receiving discrete datagrams | Small messages, real-time media, discovery, custom upper-layer transports |
| Shared memory | Explicitly mapped shared RAM region | High-volume zero/low-copy data; **requires manual synchronization** |
| Message queue / broker | Buffered message records via intermediary | Decoupled producers/consumers, durable queues, retry/ACK contracts |
| RPC / HTTP | Structured app protocol atop transport | Schema-driven request/response services |

No single IPC mechanism fits every problem. Sockets shine when you want a **uniform client–server interface** adaptable across both single-host and networked deployments.

### 2.3. A Socket Is Not a Shared Global Variable

When process A calls `send`, it does not assign a variable inside process B. Data travels through protocol layers and OS buffers; process B calls `recv` or async reads to receive raw bytes and **deserialize, validate, and update its own state**.

~~~mermaid
flowchart LR
    A["A: data object"] --> B["Serialize / encode"]
    B --> C["Send bytes via socket"]
    C --> D["Kernel / transport"]
    D --> E["Receive bytes"]
    E --> F["Parse / validate"]
    F --> G["B: update state"]
~~~

This separates **value-serialized data** from **RAM references**. Even when local IPC optimizes copies or passes file descriptors, two processes **never share a Python object pointer** simply by opening a socket.

### 2.4. Communication Is a Two-Sided Contract

Two programs talking successfully must agree on:

- **Address/endpoint:** which process and interface to talk to?
- **Transport:** TCP, UDP, Unix domain socket, or another interface?
- **Encoding:** UTF-8, JSON, binary, Protobuf, or another wire format?
- **Framing:** how are individual messages separated in a byte stream?
- **Semantics:** is each message a command, result, error, or event?
- **Deadlines/retries:** when to give up, retry, and avoid duplicate side effects?
- **Security:** who may connect, who sent this, and is TLS required?

A matching TCP IP/port alone does not create a working protocol. If one side sends JSON while the other expects fixed binary structs, the socket connects cleanly while **the application fails completely**.

## 3. Sockets, Endpoints, Addresses, and Ports

### 3.1. A Socket Is an OS-Managed Object

In standard socket APIs, programs create a socket by specifying:

1. **Address family/domain:** addressing scheme, such as IPv4 or Unix domain.
2. **Socket type:** communication semantics, such as stream or datagram.
3. **Protocol:** underlying transport, usually defaulted by the OS from family + type.

In Python:

~~~python
import socket

# Unconnected IPv4 TCP stream socket.
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.close()
~~~

On POSIX systems, a socket is referenced via a **file descriptor**—a small non-negative integer inside that process's descriptor table. On Windows, Winsock uses socket handles with platform differences; never assume an integer descriptor from process A means the same thing inside process B.

### 3.2. TCP Endpoints Combine IP Address and Port

An endpoint is typically an **(IP address, port)** pair:

~~~text
Server endpoint: 127.0.0.1:8080
Client endpoint: 127.0.0.1:53124   (example ephemeral source port)
~~~

**`127.0.0.1`** is the IPv4 loopback address. Traffic stays inside the host's IP stack without touching physical LAN links. **`8080`** is a commonly used test port, not permanently owned by any single program.

A live TCP connection is uniquely identified by its endpoint pair, forming a **4-tuple**:

\[
(\text{source IP},\ \text{source port},\ 
 \text{destination IP},\ \text{destination port}).
\]

When distinguishing across TCP vs. UDP, the protocol joins to make a **5-tuple**. **One port number alone never uniquely identifies a connection**; a server listening on one port handles many concurrent TCP connections from distinct clients.

### 3.3. An IP Address Is Not a Process ID

One process can open **many sockets** and connections. Multiple processes can bind different ports on the same IP; one process can handle both IPv4 and IPv6 across multiple interfaces.

~~~text
Machine 192.0.2.10
  ├─ Web server: 192.0.2.10:443
  ├─ Test API:   127.0.0.1:8080
  └─ Client:     192.0.2.10:53210 → remote server:443
~~~

`192.0.2.10` belongs to a **documentation test IPv4 range**, not a live external server. The OS links sockets, transport state, processes, and permissions via kernel tables; **PID ↔ port** is never a rigid 1-to-1 identity.

### 3.4. Loopback, Wildcard, and Specific Interface Binds

Common server bind targets:

| Bind Address | General Meaning |
| --- | --- |
| `127.0.0.1` | IPv4 loopback on that host/namespace only |
| `0.0.0.0` | IPv4 wildcard: listen on all applicable local IPv4 interfaces |
| `::1` | IPv6 loopback |
| `::` | IPv6 wildcard; dual-stack IPv4 behavior depends on `IPV6_V6ONLY` and OS |
| Specific interface IP | Listens solely on that selected local interface address |

**Binding `0.0.0.0` does not mean clients connect to `0.0.0.0`.** Clients connect to a **routable destination IP for that server**, such as `127.0.0.1` locally or a LAN/public IP over the network.

Wildcard binds **widen exposure** across interfaces; for unauthenticated test services, **prefer loopback**. Firewalls, routes, and NAT still govern real reachability—wildcard binding never automatically opens Internet access.

### 3.5. Valid Port Numbers

In TCP and UDP, ports are 16-bit unsigned integers spanning **0 through 65535**. Passing port **`0`** to `bind` asks the OS to **assign an available ephemeral port**, handy in automated tests to avoid hardcoded collisions:

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.bind(("127.0.0.1", 0))
    chosen_port = listener.getsockname()[1]
    print("OS-assigned port:", chosen_port)
~~~

This snippet only calls `bind` and closes immediately—without `listen`, it **never starts a listening TCP server**, nor does closing it reserve that port afterward. To avoid test races, **keep the listener open and hand its assigned port** to the test client.

### 3.6. A DNS Hostname Is Not a Final Socket Address

Programs often start with a domain like `example.com`, yet connecting over IP requires resolving **concrete IPv4/IPv6 addresses** via DNS and OS policy. One hostname can return **multiple addresses**, and selection order can vary between calls.

~~~text
"service.example"
       |
       v
DNS / name resolution
       |
       +---- IPv4 address
       +---- IPv6 address
       |
       v
Select endpoint / connect
~~~

Name resolution can fail or stall independently of TCP `connect`. DNS **does not authenticate servers**; secure apps must still verify server identity, typically via TLS with proper hostname validation.

### 3.7. Unix Domain Sockets Do Not Use IP or Ports

With **`AF_UNIX`**, endpoints use a **filesystem pathname** or OS-specific form (such as Linux abstract namespaces). Client and server talk **inside the same OS/host kernel**, never routing over IP networks.

~~~python
import socket

if hasattr(socket, "AF_UNIX"):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.close()
~~~

`AF_UNIX` portability and feature support vary by OS/version, so check support explicitly. With pathname sockets, directory permissions and cleanup of stale socket files are part of your design. **Unix domain sockets are not TCP sockets on hidden ports**—they are a separate address family altogether.

## 4. TCP Connection Lifecycle: How Server and Client Coordinate

### 4.1. What TCP Guarantees (and Does Not Guarantee)

TCP is a **connection-oriented** protocol delivering an ordered byte stream between two endpoints while the connection stays healthy. Mechanisms like **sequence numbers, ACKs, retransmissions, flow control, and congestion control** recover from ordinary drops and pacing mismatches.

What TCP **never** guarantees:

- Connections stay alive forever; machines, networks, or processes crash.
- One `send` on A maps to one `recv` on B.
- Data arrives within a fixed real-time deadline.
- The peer **committed business logic** just because the sender's kernel accepted bytes.
- Data is automatically encrypted or peer identities verified.

Reliable transport byte delivery **is not the same as** **exactly-once business transactions**.

### 4.2. Server: `socket -> bind -> listen -> accept`

Standard TCP server flow:

~~~mermaid
flowchart TD
    A["socket(AF_INET, SOCK_STREAM)"] --> B["bind(local_ip, port)"]
    B --> C["listen(backlog)"]
    C --> D["accept() waits for completed connection"]
    D --> E["Returns connected_socket + peer_address"]
    E --> F["send/recv on connected_socket"]
    F --> G["close connected_socket"]
    G --> D
~~~

Step meanings:

1. **`socket`:** allocates an unbound socket object.
2. **`bind`:** attaches a local IP/port permitted by the OS (fails if unauthorized, invalid IP, or port already bound).
3. **`listen`:** marks the socket passive to queue inbound connections. **`backlog`** sizes the OS pending connection queue—it **does not cap total lifetime clients**.
4. **`accept`:** dequeues one completed connection and returns a **brand-new connected socket** plus the peer's address.
5. **`send`/`recv`:** exchanges bytes on that connected socket.
6. **`close`:** releases the process's socket handle; kernel teardown continues per TCP state machine.

### 4.3. Listening Socket vs. Connected Socket

After calling `accept`:

~~~text
Server process
   ├─ listening socket: 127.0.0.1:8080
   │     └─ accept() waits for incoming connections
   │
   ├─ connected socket A:
   │     local 127.0.0.1:8080 ↔ peer 127.0.0.1:53124
   │
   └─ connected socket B:
         local 127.0.0.1:8080 ↔ peer 127.0.0.1:53125
~~~

**One listening socket spawns many connected sockets**—one per accepted TCP connection. That is how a server on one port handles thousands of clients concurrently.

Never call `recv` on the listening socket expecting client payloads—always read and write via the **socket returned by `accept`**. Even when high-level frameworks hide this, the **listener vs. connection** distinction remains fundamental.

### 4.4. Client: `socket -> connect -> send/recv`

A client creates a TCP socket and calls `connect`:

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
    client.settimeout(5.0)
    client.connect(("127.0.0.1", 8080))
    # Exchange bytes here if a server is listening.
~~~

This snippet is **illustrative** and raises an error unless a server listens on that address and port. On blocking sockets, `connect` blocks through the handshake or raises timeout/refusal errors; on nonblocking sockets, it initiates connection in progress (`EINPROGRESS`/`BlockingIOError`) requiring readiness polling.

### 4.5. The TCP Three-Way Handshake

Standard TCP connection setup:

~~~mermaid
sequenceDiagram
    participant C as Client TCP stack
    participant S as Server TCP stack
    C->>S: SYN
    S-->>C: SYN + ACK
    C->>S: ACK
    Note over C,S: TCP connection established in kernel state machine
    Note over C,S: Server accept() can now dequeue the ready connection
~~~

This handshake runs inside the **kernel transport stack**—applications do not `sendall(b"SYN")` manually. Features like TCP Fast Open or SYN cookies alter low-level mechanics, yet the core idea stands: **both transport stacks synchronize sequence state before streaming app bytes**.

### 4.6. Successful `connect` Does Not Mean the Server Processed Anything

A completed `connect` only shows the transport handshake succeeded (possibly sitting inside the kernel accept queue)—it **does not guarantee the server app called `accept`**, read bytes, or handled the request.

Equally, server `accept` returning does not guarantee a well-behaved client: the peer might send zero bytes, send garbage, or vanish immediately. Always apply **timeouts, protocol validation, and resource limits** per connection.

### 4.7. Backlog and Accept Queue

`listen(backlog)` sizes pending connection queues awaiting `accept`. On Linux, incomplete SYN queues and completed accept queues carry kernel limits and sysctl tunables.

**Never assume `listen(5)` means the server handles only 5 clients total.** It caps queued unaccepted handshakes, not total accepted clients over time. Real concurrency limits stem from FDs, RAM, OS limits, worker pools, and I/O throughput.

### 4.8. IPv4 vs. IPv6 Listening

`AF_INET` handles IPv4; `AF_INET6` handles IPv6. Whether binding IPv6 wildcard `::` also accepts IPv4-mapped connections depends on `IPV6_V6ONLY` and OS policy—portable servers should never assume binding `::` covers IPv4 automatically.

Clients and servers commonly rely on `getaddrinfo` to iterate resolved IPv4/IPv6 endpoints per policy (important whenever DNS returns **both A and AAAA records**).

### 4.9. A Connection Is Not Shared Memory Between Two Processes

Client and server each hold **separate local socket handles**, linked purely via kernel TCP state and network packets. When one side closes its socket, the peer's variable does not disappear magically—it detects closure via **EOF on `recv`, send errors, timeouts, or protocol checks**.

Handles can be duplicated or inherited across `fork` or descriptor passing, giving multiple local processes handles to the same kernel socket—in which case socket teardown waits until **all owning handles** close. That is distinct from two peers talking across TCP.

## 5. TCP Is a Byte Stream: Sending "One Message" Does Not Guarantee Receiving "One Message"

### 5.1. Trap #1: Expecting `recv` to Match `send` Sizes

Client:

~~~python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
~~~

Server **must never assume**:

~~~python
first = conn.recv(5)   # Guaranteed b"HELLO"?
second = conn.recv(5)  # Guaranteed b"WORLD"?
~~~

TCP preserves **byte order**, yet those two writes can split across smaller chunks or merge into a single buffer. `recv(5)` can return fewer than 5 bytes even on an open healthy connection depending on arrival timing.

### 5.2. Multiple Valid Chunking Outcomes

Suppose A writes `HELLOWORLD` total:

~~~text
HELLOWORLD
~~~

Any of these `recv` sequences on B is valid:

~~~text
recv 1: "HELLO"      recv 2: "WORLD"
recv 1: "H"          recv 2: "ELL"   recv 3: "OWORLD"
recv 1: "HELLOWOR"   recv 2: "LD"
recv 1: "HELLOWORLD"
~~~

TCP provides zero message boundary between `HELLO` and `WORLD`. Segment boundaries, MTU, and kernel coalescing **must never be relied on as application framing**.

### 5.3. `send` vs. `sendall`

In Python's socket API:

- `sock.send(data)` may accept only a **prefix slice** of `data` and returns the **byte count accepted**, even when `data` is larger.
- `sock.sendall(data)` loops internally to transmit all bytes unless an error or timeout occurs.

Crucially, `sendall` returning **never proves the remote application read, parsed, committed, or ACKed at the app layer**. It only means the local socket accepted all bytes for transport.

If `sendall` raises halfway through, the caller **cannot know how many bytes reached the remote application**. Never blindly replay side-effecting writes without **request IDs/idempotency**.

### 5.4. `recv` Can Return Fewer Bytes Than Requested

`conn.recv(4096)` means **read at most 4096 bytes**, never "wait until 4096 bytes arrive."

Blocking `recv` waits only until *any* data (or EOF/error) arrives, returning immediately with whatever bytes are ready. Flags like `MSG_WAITALL` vary across platforms and still break on signals, EOF, and errors—an **explicit framing loop** is cleaner and portable.

### 5.5. `recv` Returning `b""`: EOF, Not "No Data Ready Yet"

On a **blocking TCP socket**, `recv` returning zero-length `b""` after the peer performs an **orderly write shutdown** and all buffered bytes are read signals **end-of-stream (EOF)**.

~~~python
chunk = conn.recv(4096)
if chunk == b"":
    # Peer closed its outbound stream cleanly; no more bytes will arrive.
    pass
~~~

When **no bytes have arrived yet** on a nonblocking socket, the OS raises **would-block** (`BlockingIOError`), never `b""`. Confusing the two triggers infinite busy loops or silent data drops.

### 5.6. You Must Define Message Boundaries Yourself

Common **framing** strategies:

| Strategy | Boundary Rule | Watch Out For |
| --- | --- | --- |
| Fixed size | Every record is exact `k` bytes | Wastes padding on short records; versioning/alignment |
| Delimiter | Ends at `\n` or sentinel byte | Must escape/encode payloads containing delimiter |
| Length-prefix | Header carries payload byte length | Validate max length before allocating buffers |
| Self-describing format | Grammar detects complete value | Needs streaming parser & malformed-input hardening |
| Connection close (EOF) | Read until EOF marks end | Unusable for multiple sequential requests on one socket |

HTTP/1.1 specifies its own header/body framing rules; HTTP/2 and HTTP/3 use binary frames and streams. A **raw TCP stream** supplies none of HTTP's, JSON's, or Protobuf's boundaries automatically.

### 5.7. Example Length-Prefixed Protocol

Simple contract:

~~~text
+-----------------------+-------------------------------+
| 4 bytes: unsigned N   | N bytes payload (UTF-8 JSON)  |
| Big-endian            | N <= MAX_MESSAGE              |
+-----------------------+-------------------------------+
~~~

Steps:

1. Read **exact 4 header bytes**.
2. Unpack a 32-bit unsigned **big-endian (network byte order)** integer `N`.
3. Reject `N` exceeding `MAX_MESSAGE`.
4. Read **exact `N` bytes**; premature EOF signals a **truncated message**.
5. Decode UTF-8, parse JSON, and **validate schema**.
6. Process and reply using the same framing contract.

Detecting complete messages is an **application protocol duty**, never a guess about `recv` chunk sizes.

### 5.8. Unicode: Character Count ≠ Byte Count

UTF-8 encodes many characters using multiple bytes:

~~~python
message = "Xin chào"
encoded = message.encode("utf-8")

print(len(message))  # Code-point count in Python str.
print(len(encoded))  # UTF-8 byte count, often larger.
~~~

Always write `len(encoded)` into byte-length headers, never `len(message)`. Receivers must also **buffer full frames before decoding UTF-8**, because an arbitrary `recv` chunk can split a multi-byte UTF-8 character in half and break `.decode("utf-8")` if run per raw chunk.

### 5.9. Network Byte Order

Binary headers containing multi-byte integers require agreed endianness—conventionally **big-endian (network byte order)** for standard Internet fields:

~~~python
import struct

length = 1024
header = struct.pack("!I", length)
assert header == b"\x00\x00\x04\x00"
assert struct.unpack("!I", header)[0] == 1024
~~~

`!` selects network byte order (big-endian) and `I` selects unsigned 32-bit integer. Never leak host CPU endianness onto the wire without agreement.

### 5.10. Stream Framing Does Not Replace Security

A valid length header only tells you **how many bytes to read**, not whether the sender or payload is trustworthy. Malicious peers can advertise huge `N`, drip bytes slowly, or nest JSON deeply. Enforce:

- **Max message size** and connection limits.
- **Total read deadlines**, not only per-`recv` timeouts.
- **Type, range, and schema validation** post-parse.
- **Memory and concurrency caps**.
- **Authentication/authorization** across trust boundaries.

Framing is necessary for correctness—**never a complete security defense**.

## 6. Python Practice: TCP Echo Between Two Processes

### 6.1. Scope and Safety

An **echo server** sends back whatever bytes clients send—great for observing transport vs. framing mechanics, never a production design.

To avoid exposing unprotected listeners externally, all demos below **bind strictly to `127.0.0.1`**. Client and server must run inside the **same host/loopback network namespace**. Note inside isolated containers, `127.0.0.1` targets only **that container's namespace loopback**, not the host or sibling containers.

Practice note: if you run these manually, save server code to `echo_server.py` and client code to `echo_client.py` **in your local study environment** and launch them in separate terminals. These are **reading examples**, not files to add to the repository.

### 6.2. Single-Client Raw Byte Echo Server

~~~python
# echo_server.py — loopback TCP demo serving one client then exiting.
import socket

HOST = "127.0.0.1"
PORT = 9010  # Example port; pick a free local port when testing.


def serve_one_client() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((HOST, PORT))
        listener.listen(1)
        listener.settimeout(30.0)  # Bound wait time in this example.
        print(f"Listening on {HOST}:{PORT}")

        conn, address = listener.accept()
        with conn:
            conn.settimeout(10.0)
            print("Accepted peer:", address)

            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    # Peer performed orderly shutdown of its write side.
                    break
                conn.sendall(chunk)

        print("Client connection closed")


if __name__ == "__main__":
    serve_one_client()
~~~

Key steps:

- Create `listener`, `bind`, and `listen`.
- `listener.accept()` returns an isolated connected `conn` and peer tuple.
- `conn.recv(4096)` reads any available chunk up to 4096 bytes.
- `conn.sendall(chunk)` transmits each chunk cleanly per blocking contract.
- When `recv` returns `b""`, loop exits and `with` closes `conn`.

This exits after **one client** and **echoes arbitrary raw chunks** without knowing any message boundaries.

### 6.3. Client: Send Payload Then Half-Close

~~~python
# echo_client.py — connects to echo_server.py.
import socket

HOST = "127.0.0.1"
PORT = 9010


def run_client() -> bytes:
    payload = "Xin chào từ client 👋".encode("utf-8")
    echoed = bytearray()

    with socket.create_connection((HOST, PORT), timeout=5.0) as sock:
        sock.settimeout(10.0)
        sock.sendall(payload)

        # Signal: client will write no more bytes in this direction.
        sock.shutdown(socket.SHUT_WR)

        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            echoed.extend(chunk)

    result = bytes(echoed)
    assert result == payload, "Echo mismatch"
    return result


if __name__ == "__main__":
    print(run_client().decode("utf-8"))
~~~

`shutdown(socket.SHUT_WR)` triggers a **write-side half-close**: the client guarantees **no further outbound bytes**, while still reading incoming echo bytes. Once the server reads everything up to EOF, it exits its loop and closes `conn`, giving the client its final EOF.

Omitting `shutdown(SHUT_WR)` while both sides wait to read until EOF triggers a **protocol deadlock**:

- Client waits for server close.
- Server waits for more client bytes or EOF.

This shows why protocols must define **explicit end-of-message/end-of-stream signals**, never just calling `sendall`.

### 6.4. Two Terminals and Startup Order

~~~sh
# Terminal A:
python echo_server.py

# Terminal B, once server is listening:
python echo_client.py
~~~

Starting Terminal B first raises **connection refused**. Port conflicts fail `bind`. On Windows, the launcher may be `py` or `python`.

**Never rely on startup timing luck** in automated tests: bind port `0`, **keep the listener open**, pass the assigned port explicitly to the client, and use controlled readiness signaling.

### 6.5. Why Use `bytearray` Instead of Repeated `bytes` Concatenation?

Python `bytes` objects are immutable. Repeated concatenation:

~~~python
result = b""
while True:
    chunk = sock.recv(4096)
    if not chunk:
        break
    result += chunk
~~~

allocates a new buffer and copies all prior bytes on every iteration, approaching \(O(N^2)\) total bytes copied for \(n\) small fixed chunks totaling \(N\) bytes.

`bytearray.extend(chunk)` achieves far better amortized allocation. Even so, production servers must **never accumulate unbounded buffers** from peers—always enforce frame limits, streaming, and backpressure.

### 6.6. Do Not Flatten Socket Timeouts/Errors Into Empty `b""`

When `recv` times out after `settimeout`, Python raises `TimeoutError`/`socket.timeout`; resets raise `ConnectionResetError`; refused connections raise `ConnectionRefusedError`.

Never write:

~~~python
# ANTI-PATTERN — masks errors/timeouts as clean EOF.
try:
    data = sock.recv(4096)
except OSError:
    data = b""
~~~

Turning exceptions into `b""` disguises **crashes and timeouts as clean stream termination**. Handle **success, EOF, timeout, reset, and malformed data** separately.

### 6.7. Raw Echo vs. Structured Request–Response

A raw echo server forwards bytes blindly—it has no concept of two separate requests or schema errors. Real IPC protocols require **framing** and **validation**, illustrated next.

## 7. Python Practice: Framed Request–Response

### 7.1. Small Protocol Contract

Localhost demo specification:

~~~text
Transport: TCP on 127.0.0.1:9011
Request:   4-byte big-endian length N + N-byte UTF-8 JSON
Response:  4-byte big-endian length M + M-byte UTF-8 JSON
Limit:     every payload <= 1 MiB
Schema:    {"op":"multiply","a":int,"b":int}
Result:    {"ok":true,"value":int}
Error:     {"ok":false,"error":"..."}
Session:   exactly one request and one response per TCP connection
~~~

Limiting to **one request per connection** keeps the demo lifecycle simple. Supporting multiple requests per connection adds a loop, boundary EOF handling, response ordering, and optional **request IDs** for multiplexing.

### 7.2. Exact Byte Reader

~~~python
import socket


def recv_exact(sock: socket.socket, size: int) -> bytes:
    if size < 0:
        raise ValueError("size must be non-negative")

    parts: list[bytes] = []
    remaining = size

    while remaining > 0:
        part = sock.recv(remaining)
        if not part:
            raise ConnectionError("Peer hit EOF before enough bytes")
        parts.append(part)
        remaining -= len(part)

    return b"".join(parts)
~~~

This helper ignores `send` boundaries and loops until all `size` bytes arrive. Premature EOF raises a **truncated-frame error** rather than returning short data.

Production servers also add an **overall message deadline**, defeating slow-drip attackers sending 1 byte per per-read timeout interval.

### 7.3. Length-Prefixed Encode/Decode

~~~python
import struct

MAX_FRAME = 1_048_576  # 1 MiB payload.


def send_frame(sock, payload: bytes) -> None:
    if len(payload) > MAX_FRAME:
        raise ValueError("Payload exceeds limit")
    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)


def recv_frame(sock) -> bytes:
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > MAX_FRAME:
        raise ValueError("Frame too large")
    return recv_exact(sock, length)
~~~

**Validate `length` before reading payload** so forged headers cannot trigger huge allocations. The 1 MiB cap is illustrative only; Internet servers also limit connection count, bandwidth, timeouts, and total memory.

### 7.4. Self-Contained Framed Server/Client Demo

This self-contained snippet (`framed_demo.py`) can be studied or run locally in two terminals:

~~~python
# framed_demo.py — framed TCP request/response; localhost only.
import json
import socket
import struct
import sys

HOST = "127.0.0.1"
PORT = 9011
MAX_FRAME = 1_048_576


def recv_exact(sock: socket.socket, n: int) -> bytes:
    if n < 0:
        raise ValueError("Negative size")
    chunks = []
    while n > 0:
        chunk = sock.recv(n)
        if not chunk:
            raise ConnectionError("EOF mid-frame")
        chunks.append(chunk)
        n -= len(chunk)
    return b"".join(chunks)


def send_frame(sock: socket.socket, payload: bytes) -> None:
    if len(payload) > MAX_FRAME:
        raise ValueError("Frame exceeds 1 MiB")
    sock.sendall(struct.pack("!I", len(payload)) + payload)


def recv_frame(sock: socket.socket) -> bytes:
    size = struct.unpack("!I", recv_exact(sock, 4))[0]
    if size > MAX_FRAME:
        raise ValueError("Frame exceeds 1 MiB")
    return recv_exact(sock, size)


def encode_json(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def process_request(payload: bytes) -> dict:
    try:
        obj = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeError):
        return {"ok": False, "error": "Invalid JSON/UTF-8"}

    if not isinstance(obj, dict) or obj.get("op") != "multiply":
        return {"ok": False, "error": "Unsupported operation"}

    a, b = obj.get("a"), obj.get("b")
    # bool subclasses int in Python; reject booleans explicitly.
    if type(a) is not int or type(b) is not int:
        return {"ok": False, "error": "a and b must be integers"}

    if not (-1_000_000 <= a <= 1_000_000 and
            -1_000_000 <= b <= 1_000_000):
        return {"ok": False, "error": "Value out of range"}

    return {"ok": True, "value": a * b}


def run_server() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((HOST, PORT))
        listener.listen(1)
        listener.settimeout(30.0)
        print(f"Ready on {HOST}:{PORT}")

        conn, peer = listener.accept()
        with conn:
            conn.settimeout(5.0)
            request = recv_frame(conn)
            response = process_request(request)
            send_frame(conn, encode_json(response))
        print("Served one request from", peer)


def run_client() -> None:
    request = {"op": "multiply", "a": 6, "b": 7}
    with socket.create_connection((HOST, PORT), timeout=5.0) as conn:
        conn.settimeout(5.0)
        send_frame(conn, encode_json(request))
        response = json.loads(recv_frame(conn).decode("utf-8"))

    assert response == {"ok": True, "value": 42}
    print("Response:", response)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("server", "client"):
        raise SystemExit("Usage: python framed_demo.py server|client")

    if sys.argv[1] == "server":
        run_server()
    else:
        run_client()
~~~

Running across **two terminals on the same localhost**:

~~~sh
# Terminal A:
python framed_demo.py server

# Terminal B:
python framed_demo.py client
~~~

Expected output on Terminal B:

~~~text
Response: {'ok': True, 'value': 42}
~~~

This shows **expected output when run successfully**, not captured runtime logs. Port conflicts, missing server, or host firewalls require normal error handling.

### 7.5. Why This Beats Raw `recv(1024)`

Two critical improvements:

1. **Framing:** the server reads **exact 4 header bytes** then **exact `N` payload bytes**, independent of TCP chunking.
2. **Validation:** the server validates UTF-8, JSON structure, operation name, integer types, and bounds rather than trusting connected sockets blindly.

Still, this demo is not a production server: it accepts **only one client**, lacks TLS/authentication, lacks overall slow-client deadlines, and omits request IDs, logging, cancellation, and concurrency.

### 7.6. Why Not Call `json.loads(sock.recv(4096))`?

One `recv(4096)` can yield **partial JSON**, **two coalesced JSON messages**, or a split mid-UTF-8 character. Parse errors do not mean the client sent bad JSON—simply **unframed reads**.

Follow the strict pipeline: **read full frame per protocol -> decode UTF-8 -> parse JSON -> validate -> execute**.

### 7.7. What Level Does `{"ok": true}` Confirm?

Even `{"ok": true}` must specify **what `ok` guarantees**:

- Bytes received?
- Parsed and validated?
- Queued for async worker?
- Computed in memory?
- Durably committed to disk/database?

For multiplication, computing in RAM is complete. For payments/orders, returning `ok` before durable commit lets crashes lose "confirmed" work. **TCP transport ACKs never substitute for app commit confirmations.**

### 7.8. Should App Frames Carry Checksums?

TCP already includes a basic checksum for wire errors, yet multi-hop storage/transfer pipelines sometimes verify end-to-end **hashes/checksums**. Still, **unkeyed checksums** provide zero authentication or tamper protection against active attackers.

To guard confidentiality and integrity in transit, rely on **TLS or properly designed cryptographic protocols** with key management—never invent "security" by slapping an unkeyed hash into JSON.

## 8. UDP: Sending Datagrams Without a TCP Connection

### 8.1. UDP Is Not "Faster TCP With Connection Setup Removed"

**UDP (User Datagram Protocol)** is a **datagram** transport: a socket sends discrete datagrams to target addresses and receives discrete datagrams tagged with sender addresses. Raw UDP omits:

- TCP-style handshakes.
- Delivery guarantees or automatic retransmissions.
- Arrival ordering guarantees.
- Duplicate suppression.
- Built-in flow control or congestion control.

UDP fits protocols whose **messages are independent**, need custom staleness/latency policies, or layer custom reliability above UDP. **QUIC** runs atop UDP while adding encrypted handshakes, reliability, flow/congestion control, and multiplexed streams—never dismiss every UDP-based protocol as unreliable.

### 8.2. Transport Preserves Datagram Boundaries

Each UDP `sendto` emits **one datagram**, and each `recvfrom` reads **one datagram**. Unlike TCP, the transport itself preserves message boundaries:

~~~text
Sender:
    sendto("ONE")
    sendto("TWO")

Receiver:
    recvfrom(...) -> One datagram, maybe "ONE" or "TWO".
    recvfrom(...) -> The other datagram if it arrives undropped.
~~~

**There is zero guarantee** both arrive or arrive in order. If your receive buffer is **smaller than the incoming datagram**, the OS/API **truncates trailing bytes** (and may set a truncation flag). Unlike TCP streams, discarded bytes cannot be recovered on the next `recvfrom`.

### 8.3. Minimal Localhost UDP Server

~~~python
# udp_server.py — one datagram, one reply.
import socket

HOST = "127.0.0.1"
PORT = 9012


def run_server() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, PORT))
        sock.settimeout(30.0)
        payload, peer = sock.recvfrom(2048)
        print("Received from", peer, "payload:", payload)
        sock.sendto(b"ack:" + payload, peer)


if __name__ == "__main__":
    run_server()
~~~

`bind` picks the local UDP port to receive on. **Never call `listen` or `accept`**—UDP has no connection queue. `recvfrom` returns **one datagram's payload** plus the peer address for replying via `sendto`.

### 8.4. Minimal UDP Client

~~~python
# udp_client.py — run while udp_server.py is waiting.
import socket

HOST = "127.0.0.1"
PORT = 9012


def run_client() -> bytes:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(5.0)
        sock.sendto(b"ping", (HOST, PORT))
        response, peer = sock.recvfrom(2048)
        assert peer[0] == HOST
        return response


if __name__ == "__main__":
    print(run_client())  # Expects b"ack:ping" if server processed it.
~~~

Still illustrative with **zero authentication**. Calls time out if datagrams drop or no server listens. Successful `sendto` **never confirms peer reception**; even `ack:ping` is merely an app-defined message echo.

### 8.5. UDP `recvfrom` Can Return Valid Empty Payloads

A UDP datagram **can carry 0 payload bytes**. Thus `recvfrom` returning `b""` **never means TCP EOF**. Never reuse `if not data: break` blindly across both TCP and UDP.

| Situation | TCP `recv` | UDP `recvfrom` |
| --- | --- | --- |
| Reading bytes | Arbitrary stream slice | One datagram (truncated if buffer too small) |
| Receiving `b""` | Inbound EOF after orderly shutdown | Valid 0-byte datagram |
| Nonblocking empty | Would-block (`BlockingIOError`) | Would-block (`BlockingIOError`) |
| Multiple sends | Coalesced or split across reads | Distinct datagram boundaries |
| Packet loss | Retransmits or reports connection error | Raw UDP never retransmits |
| Ordering | Ordered byte stream | No datagram ordering guarantee |

### 8.6. What Does `connect` on a UDP Socket Do?

A UDP socket **can** call `connect(peer_addr)`, storing a **default peer** for `send`/`recv` and filtering inbound packets from other peers per OS API. It **never performs a TCP 3-way handshake**, creates no stream, and never confirms the peer is alive.

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.connect(("127.0.0.1", 9012))
    sock.send(b"hello")  # Sends datagram to default peer.
~~~

Same method name, **completely different transport semantics**—never treat UDP `connect()` succeeding as proof a server accepted anything.

### 8.7. Datagram Size and Fragmentation

IP enforces **MTU** limits and Path MTU rules. Huge UDP payloads risk:

- Rejection by OS/API limits.
- IP fragmentation where permitted.
- Total datagram loss if *any* single fragment drops or firewalls block fragments.
- Higher latency and app chunking complexity.

Over IPv4 without IP options, theoretical UDP payload maxes out at **65,507 bytes** (`65,535 − 20 IPv4 − 8 UDP`), yet **practical safe limits are far smaller** due to MTU, IPv6, and middleboxes.

Internet apps keep **datagrams comfortably below Path MTU** or implement chunking—never assume "65 KB UDP works everywhere."

### 8.8. Where UDP Fits Well

Good candidates for UDP or UDP-layered protocols:

- Classic DNS lookups (paired with truncation fallback to TCP/EDNS/DoT/DoH).
- Live games, voice, and video where **stale updates lose value**.
- Controlled LAN telemetry/discovery under explicit policies.
- QUIC/HTTP/3, where reliability and security live **inside QUIC**, not raw UDP.

Never pick UDP just because "it's faster than TCP." Decide where **reliability, ordering, congestion control, and security** belong.

## 9. Same-Machine Communication: Unix Domain Sockets, `socketpair`, and Pipes

### 9.1. `AF_UNIX` Provides Local Kernel IPC Sockets

**Unix domain sockets** let processes on the same OS exchange data without IP routing. Often bound to filesystem pathnames, they support standard filesystem permissions.

~~~text
Process A ── AF_UNIX socket ── kernel ── AF_UNIX socket ── Process B
                    (no IP or TCP port required)
~~~

Benefits: clean local endpoints, bypassed network routing overhead, and optional **peer credentials** (`SO_PEERCRED`) or **file descriptor passing** on supporting systems.

Never claim `AF_UNIX` is **always faster than TCP loopback** on every workload—benchmark payload sizes, message counts, and OS behavior first.

### 9.2. Cleaning Up Pathname Sockets Safely

Binding an `AF_UNIX` pathname creates a **socket entry in the filesystem**. After closing the listener, that **stale pathname file often remains**, blocking the next `bind` unless cleaned cleanly.

Never blindly `unlink` arbitrary existing paths by name—you risk deleting another running instance's active socket or hitting symlink/TOCTOU races. Instead:

- Place sockets inside an access-controlled directory.
- Give socket names clear ownership and lifecycle.
- Verify **file type (`S_ISSOCK`) and ownership** safely before cleanup.
- Manage lifecycles via a supervisor or clean shutdown hooks.

Linux also supports **abstract namespace Unix sockets** (no filesystem path), which are Linux-specific rather than portable across all POSIX OSes.

### 9.3. `socketpair`: Two Pre-Connected Sockets

Where supported, `socket.socketpair()` creates a **connected pair of sockets** useful inside one process or across `fork`/handle inheritance without DNS, IPs, or ports:

~~~python
import socket

left, right = socket.socketpair()
try:
    left.sendall(b"A")
    assert right.recv(1) == b"A"

    right.sendall(b"B")
    assert left.recv(1) == b"B"
finally:
    left.close()
    right.close()
~~~

Here both ends stay in one process to demonstrate the API. Sharing across processes requires OS inheritance/transfer mechanics (`fork` with `AF_UNIX` on POSIX; Windows `socketpair` behavior varies by Python/OS).

### 9.4. Real Two-Process IPC with `fork` and `socketpair` (POSIX)

POSIX-only demo using `os.fork` across **parent and child processes** (for study only—avoid `fork` inside multithreaded programs unless you understand fork-safety):

~~~python
import os
import socket


def demo_parent_child() -> None:
    parent_sock, child_sock = socket.socketpair(
        socket.AF_UNIX, socket.SOCK_STREAM
    )
    pid = os.fork()

    if pid == 0:
        # Child keeps only child_sock.
        parent_sock.close()
        exit_status = 1
        try:
            data = child_sock.recv(1)
            if data == b"A":
                child_sock.sendall(b"B")
                exit_status = 0
        finally:
            child_sock.close()
        os._exit(exit_status)

    # Parent keeps only parent_sock.
    child_sock.close()
    try:
        parent_sock.sendall(b"A")
        assert parent_sock.recv(1) == b"B"
    finally:
        parent_sock.close()

    _, status = os.waitpid(pid, 0)
    assert os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0


if __name__ == "__main__":
    demo_parent_child()
~~~

Each side reads **one single byte**, so `recv(1)` gets 1 byte or EOF/error. Larger messages still require **framing and `recv_exact`** just like TCP.

`os.waitpid` reaps the child exit status to prevent POSIX zombie processes. `os._exit` is used deliberately in low-level forked children to skip Python's normal parent teardown handlers—not for normal program exits.

**Limits:** this toy example lacks crash supervision if child or parent fails before `waitpid`; it illustrates **socketpair IPC and parent/child handle cleanup**, not a production worker supervisor.

### 9.5. Pipes vs. Sockets

A standard POSIX pipe is a **unidirectional byte stream** (one read end, one write end). Stream sockets support **bidirectional communication** with richer transport APIs; bidirectional pipes require **two pipes**.

~~~text
Single pipe:
Process A [write end] ─── bytes ───> [read end] Process B

Stream socketpair:
Process A [socket A] <── bytes ──> [socket B] Process B
~~~

POSIX/Linux guarantees small atomic pipe writes up to `PIPE_BUF` under strict rules—never extrapolate that atomicity blindly to sockets or larger writes. Neither pipes nor stream sockets frame multi-record payloads automatically.

### 9.6. Shared Memory vs. Sockets

**Shared memory** maps the same physical memory pages into multiple processes, slashing **serialization and copy overhead** for huge payloads. However:

- You must design memory layout and lifetime carefully.
- You must **synchronize concurrent access** with mutexes, semaphores, or atomics.
- You must handle one process crashing mid-write.
- Sharing RAM gives zero built-in message framing or retries.

Sockets enforce isolated memory and clean protocols; shared memory maximizes speed at **much higher synchronization and ownership complexity**.

### 9.7. Descriptor Passing Over Unix Domain Sockets

On supporting POSIX OSes, `AF_UNIX` sends **ancillary data** (`SCM_RIGHTS`) to transfer open file descriptors between processes—creating a valid descriptor inside the receiver pointing to the same kernel file/socket.

This transfers **kernel capability**, not a plain integer FD (`5` in process A means nothing as plain bytes in process B).

Supervisor processes use it to hand accepted sockets to workers or grant controlled file access, subject to strict **permissions, FD caps, and cleanup**. Internet TCP sockets lack this feature.

### 9.8. Picking Local-Host IPC

| Scenario | Reasonable Starting Choice | Why |
| --- | --- | --- |
| Simple one-way parent–child bytes | Pipe | Simple setup, pairs cleanly with stdin/stdout |
| Same-host client–server RPC | `AF_UNIX` stream or TCP loopback | Clean protocol framing and clear boundaries |
| Same code across local and remote hosts | Configurable TCP/IP | Works over network without redesign |
| Huge zero-copy data streams | Shared memory + synchronization | Avoids kernel/serialization copies |
| Durable multi-worker async tasks | Persistent message queue/broker | Decouples lifetimes with durable ACKs |
| Passing open handles locally (POSIX) | `AF_UNIX` + `SCM_RIGHTS` | Hands off live kernel objects safely |

Do not force TCP onto every local pair, nor assume raw sockets provide the **durable persistence** of a message broker across crashes.

## 10. Blocking, Nonblocking, and Serving Many Connections

### 10.1. Blocking Sockets: Simple, Yet Stalls One Thread per Wait

By default, sockets operate in **blocking** mode, suspending the calling thread until data/space arrives or timeout/error fires:

~~~text
Server thread:
  accept() ───── wait for client ────> new connection
  recv() ─────── wait for bytes ─────> bytes / EOF / error
  sendall() ──── may wait for buffer > sent all / error
~~~

Great for simple single-client scripts, yet on a single-threaded server, a slow client A stalls `accept()` indefinitely from picking up waiting client B.

**Blocking never freezes the whole OS**—other threads/processes keep running—yet **the thread making the call stalls**, forcing servers to choose a concurrency model.

### 10.2. Thread-per-Connection or Process-per-Connection

Simple architecture:

~~~text
Listening thread
   |
   +--> accept client A --> worker A
   |
   +--> accept client B --> worker B
   |
   +--> accept client C --> worker C
~~~

Pros: sequential blocking code per handler. Cons: **stacks, scheduling overhead, context switches, lock contention, and OS FD/memory limits**.

Never spawn unbounded threads/processes per client—bursts or slowloris attacks exhaust RAM/FDs fast. Use **bounded worker pools**, connection quotas, timeouts, and load shedding.

### 10.3. Nonblocking Sockets

In nonblocking mode, `recv`/`send` return immediately—raising **`BlockingIOError`** (`EAGAIN`/`EWOULDBLOCK`) when nothing is ready right now:

~~~python
import socket

left, right = socket.socketpair()
try:
    left.setblocking(False)
    try:
        left.recv(1024)  # Peer sent nothing yet; socket stays open.
    except BlockingIOError:
        print("No data yet; wait for readiness")
    else:
        raise AssertionError("Expected would-block")
finally:
    left.close()
    right.close()
~~~

In real apps, distinguish **`EAGAIN`/`EWOULDBLOCK`** cleanly from real socket errors (`ConnectionResetError`, `NotConnected`, bad FD)—never swallow every `OSError` as "try again later."

Critically, setting `setblocking(False)` **does not magically make code async**: you must register sockets for **readiness** and track partial frame buffers explicitly.

### 10.4. Avoid Busy Polling

Broken pattern:

~~~python
# DO NOT DO THIS in an event loop:
while True:
    try:
        chunk = sock.recv(4096)
    except BlockingIOError:
        continue  # Burns 100% CPU spinning.
~~~

That spins millions of syscalls per second doing zero work. Use **I/O multiplexing** or an event loop sleeping until kernel readiness events wake it.

### 10.5. `select`, `poll`, `epoll`, `kqueue`, and Completion I/O

OSes monitor many descriptors concurrently via:

- **`select`:** classic portable API with FD count limits and linear scan cost.
- **`poll`:** avoids `FD_SETSIZE` cap while still scanning descriptor arrays.
- **`epoll`:** scalable Linux I/O readiness API for large FD sets.
- **`kqueue`:** BSD/macOS scalable event notification API.
- **Completion I/O** (e.g., Windows IOCP, Linux `io_uring`): notifies upon *completed* async operations rather than readiness alone.

Python's `selectors.DefaultSelector` selects an appropriate OS backend automatically. Never treat `epoll` as universal across macOS/Windows or ignore readiness vs. completion semantics.

### 10.6. What Readiness Means

A **readable** event signals bytes are buffered—or **EOF/socket error** is pending. A **writable** event signals send buffer room exists right now—it **does not promise** a 100 MB write finishes in one call.

Even after a writable wakeup, `send` may send a **partial slice** or hit `BlockingIOError`; the event loop must track an **outbound queue + offset** until completely flushed.

### 10.7. Per-Connection State Machine

A nonblocking framed server tracks state explicitly per socket:

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTED
    CONNECTED --> READ_HEADER: Readable
    READ_HEADER --> READ_BODY: 4 header bytes complete
    READ_BODY --> PROCESS: N payload bytes complete
    PROCESS --> WRITE_RESPONSE: Response serialized
    WRITE_RESPONSE --> CONNECTED: Flushed & connection stays open
    CONNECTED --> CLOSED: EOF / timeout / error
    READ_HEADER --> CLOSED: Premature EOF / invalid frame
    READ_BODY --> CLOSED: Premature EOF / limit exceeded
    WRITE_RESPONSE --> CLOSED: Error / protocol close
    CLOSED --> [*]
~~~

One-shot protocols jump straight from `WRITE_RESPONSE` to `CLOSED`; multiplexed protocols like HTTP/2 manage nested stream state machines per connection.

### 10.8. `async`/`await` Does Not Replace Protocol Design

Python `asyncio` lets I/O code read sequentially while remaining event-driven:

~~~python
import asyncio
import struct

MAX_FRAME = 1_048_576


async def handle_client(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
) -> None:
    try:
        header = await reader.readexactly(4)
        (length,) = struct.unpack("!I", header)
        if length > MAX_FRAME:
            raise ValueError("Frame too large")

        payload = await reader.readexactly(length)
        # Echo payload with matching length prefix.
        writer.write(struct.pack("!I", len(payload)) + payload)
        await writer.drain()
    except (asyncio.IncompleteReadError, ValueError, ConnectionError):
        # Log and handle protocol errors in production servers.
        pass
    finally:
        writer.close()
        await writer.wait_closed()


async def serve() -> None:
    server = await asyncio.start_server(
        handle_client, "127.0.0.1", 9014
    )
    async with server:
        await server.serve_forever()


# In an appropriate test setup:
# asyncio.run(serve())
~~~

`readexactly` enforces **framing**, while `writer.drain()` provides **asyncio stream backpressure**. Yet this snippet lacks **TLS/auth, overall deadlines, concurrency limits, and graceful shutdown**—it illustrates **event-loop I/O orchestration** only.

### 10.9. An `await` Task Does Not Run on Its Own CPU Core

One event loop multiplexes thousands of I/O-waiting coroutines on a **single thread** (**concurrency**, not multi-core **CPU parallelism**).

Any long blocking CPU calculation inside a coroutine starves every other connection on that event loop. Offload heavy CPU work to worker processes or native threads while weighing IPC/GIL overhead.

### 10.10. Never Let Multiple Threads Write Unsynchronized to One Socket

If two threads interleave `send(header)` and `send(payload)` on **one TCP socket** without locking or a dedicated writer queue:

~~~text
Thread A: send(header_A), send(payload_A)
Thread B: send(header_B), send(payload_B)

Receiver may observe:
header_A | header_B | payload_A | payload_B
~~~

That interleaving corrupts length-prefixed framing fatally. Route all writes through **one dedicated writer task/queue per connection** or synchronize complete frame writes atomically.

## 11. Buffers, Backpressure, Flow Control, and Performance

### 11.1. Bytes Sit in Multiple Buffers Along the Path

~~~text
Client application
   |
   v
User-space encoding / outgoing queue
   |
   v
Kernel send buffer ── TCP/IP / network ──> Kernel receive buffer
                                             |
                                             v
                                      Server recv()
                                             |
                                             v
                                      Parser / worker queue
~~~

`sendall` returning never means bytes jumped directly into the remote handler function—bytes travel across multiple buffers, queues, links, and OS schedulers.

### 11.2. TCP Flow Control

TCP **flow control** matches sender rate to receiver capacity. When a slow receiver stops calling `recv`, its receive buffer fills and it advertises a **tiny or zero receive window (`rwnd`)**, halting further sender segments:

~~~text
Fast sender   →   Slow receiver
      |                |
      v                v
Send buffer fills   Recv buffer fills
      |
      v
send() returns fewer bytes / would-block
sendall() stalls waiting for space
~~~

Blocking `sendall` stalls on backpressure; nonblocking writers retain unsent slices until writable; async writers pause at `await writer.drain()`.

### 11.3. Congestion Control vs. Flow Control

**Flow control** protects the *receiver*. **Congestion control** protects the *network* from overload.

Both cap throughput independently: a blazingly fast server still stalls over a lossy congested WAN link (`cwnd`), while a clean gigabit LAN stalls if the remote app stops draining its socket (`rwnd`).

### 11.4. Propagate Backpressure All the Way to the Producer

Broken queue design:

~~~text
Producer generates 50,000 messages/s
   ↓
Unbounded outgoing queue
   ↓
Socket sends only 5,000 messages/s
   ↓
RAM climbs endlessly → OOM crash
~~~

Enlarging socket buffers or adding threads without **throttling the producer** leaves the backlog growing by **45,000 messages/s** in this model. Apply real backpressure:

- **Bounded queues** capping queued messages/bytes.
- **Producer blocking/`await`** when queues fill.
- **Load shedding / fast rejection** per service contract.
- **Batching/compression** where beneficial.
- **Durable disk spill** only if retention justifies the I/O cost.

Never treat an unbounded RAM queue as a "fix" for slow clients—it merely trades stalls for OOM crashes.

### 11.5. Serialization Time Lower Bound

Sending \(N\) payload bytes across effective bandwidth \(B\) bytes/sec takes at least:

\[
T_{\mathrm{serialization}}\ge\frac{N}{B}.
\]

For a 1 MiB (\(1{,}048{,}576\)-byte) payload on a decimal 10 Mbit/s path:

\[
B=\frac{10{,}000{,}000}{8}
=1{,}250{,}000\ \mathrm{bytes/s},
\]

\[
T\ge
\frac{1{,}048{,}576}{1{,}250{,}000}
\approx0.839\ \mathrm{s}.
\]

This is an **ideal payload floor**, excluding TCP/IP/TLS headers, RTTs, congestion ramps, loss, and app overhead.

### 11.6. Latency vs. Bandwidth

**Latency** measures elapsed time from request to response; **bandwidth/throughput** measures data volume or work per second.

A 1 Gbit/s link with 100 ms RTT still waits 100+ ms per round-trip handshake; a sub-millisecond loopback socket can still throttle on CPU copies, serialization, or single-core limits. Never estimate small-RPC latency from \(1/B\) alone—**round-trips** dominate tiny requests while **bandwidth and pipelining** dominate bulk transfers.

### 11.7. Bandwidth–Delay Product (BDP)

**BDP** approximates the unacknowledged bytes needed "in flight" to saturate bandwidth \(B\) across one RTT:

\[
\mathrm{BDP}=B\times RTT.
\]

For 100 Mbit/s with 100 ms RTT:

\[
\mathrm{BDP}
=\frac{100{,}000{,}000}{8}\times0.1
=1{,}250{,}000\ \mathrm{bytes}
\approx1.25\ \mathrm{MB}.
\]

Too small an in-flight window leaves pipes underutilized. Modern OSes auto-tune TCP buffers and window scaling—blindly setting huge `SO_SNDBUF` manually often hurts more than helps.

### 11.8. Queueing and Little's Law

In a steady-state system with average arrival/completion rate \(\lambda\) items/s and average time in system \(W\) seconds:

\[
L=\lambda W,
\]

where \(L\) is average items inside the **exact same system boundary**.

At 100 requests/s averaging 0.5 s latency each, roughly \(100\times 0.5=50\) requests sit active in the system at any instant—many **waiting in network, DB, or worker queues** rather than burning CPU. That is why rising concurrency inflates queueing latency long before CPU hits 100%.

### 11.9. Socket Tuning vs. Correctness

Socket options (`TCP_NODELAY`, buffer sizes, `SO_REUSEADDR`, `SO_REUSEPORT`) vary across OSes and cannot cure broken architecture:

- `TCP_NODELAY` disables Nagle coalescing where applicable; it **never guarantees** one `send()` equals one wire packet.
- `SO_REUSEADDR` behaves differently on Linux, BSD/macOS, and Windows—never a blanket permit for two servers to steal one live port.
- `SO_REUSEPORT` requires explicit OS support and rules.
- Oversized buffers bloat RAM and queue latency.

**Fix framing, backpressure, and real bottlenecks first**, then benchmark controlled workloads before tuning socket flags.

## 12. Closing Connections: EOF, Half-Close, Reset, and `TIME_WAIT`

### 12.1. Two Independent Directions of a TCP Connection

Logically, TCP carries two streams:

~~~text
Client  ------ bytes from client ------> Server
Client  <----- bytes from server ------- Server
~~~

Each write direction can close **independently**, enabling clients to send a request, declare **done sending**, and still read the server's reply cleanly.

### 12.2. `shutdown` vs. `close`

In Python:

~~~python
sock.shutdown(socket.SHUT_WR)
~~~

signals EOF on the local outbound stream while keeping the inbound stream readable (`SHUT_RD` and `SHUT_RDWR` carry platform-specific semantics—check OS docs before relying on them).

`sock.close()` releases the **process's handle/descriptor**. It does not mean "server finished processing everything," nor does it necessarily trigger instant peer EOF if another process/FD still references that socket.

### 12.3. `FIN` and Orderly Teardown

During **orderly TCP close**, the sender transmits `FIN` after outbound bytes; once the receiver consumes all prior bytes, `recv` returns `b""`:

~~~mermaid
sequenceDiagram
    participant A as Client
    participant B as Server
    A->>B: Request bytes
    A->>B: FIN (shutdown write side)
    B-->>A: Response bytes
    B-->>A: FIN (close server write side)
    Note over A,B: The two directions can close at different times
~~~

Actual TCP state machines also handle simultaneous close and aborts cleanly.

### 12.4. `RST` and Abrupt Resets

Connections can end abruptly via **RST** from network issues, OS timeouts, or peer crashes, raising `ConnectionResetError` or `BrokenPipeError`.

Never:

- Equate every reset with intentional business rejection.
- Assume reset proves the peer never processed earlier bytes.
- Blindly retry **order/payment commands** just because a socket reset after sending the request.

Resets reflect **transport state**, not durable transaction outcomes—rely on **IDs, durable state, and idempotency**.

### 12.5. `sendall` Succeeded, Response Dropped: Ambiguous Outcome

~~~text
Client sendall(request) succeeds
           |
           v
Server reads request, executes DB COMMIT
           |
           X   Connection drops before response reaches client
           |
Client times out or gets reset
~~~

The DB **committed**, yet the client saw an error. Blindly resending without an **idempotency key** creates duplicate mutations.

Keep all three levels distinct:

1. **Sender transport accepted bytes**.
2. **Peer parsed bytes**.
3. **Business transaction committed / outcome queryable**.

### 12.6. `TIME_WAIT` Is Not a Process Descriptor Leak

In TCP's state machine, the active-closing side holds **`TIME_WAIT`** briefly so delayed duplicate segments expire safely before reusing the exact same 4-tuple.

Seeing `TIME_WAIT` entries in `ss`/`netstat` after closing sockets **does not mean your Python process leaked file descriptors**. By contrast, lingering `ESTABLISHED` sockets held open forever by unclosed wrappers *are* application connection leaks. Always separate:

- Open descriptors inside the process?
- Kernel TCP state (`TIME_WAIT` vs. `ESTABLISHED`)?
- Owning process?
- Missing app timeouts/closes?

### 12.7. Immediately Rebinding a Just-Closed Port

Restarting a TCP server can fail `bind` with **address already in use** due to lingering sockets, child processes holding inherited handles, or OS socket reuse rules.

`SO_REUSEADDR` semantics differ across Linux, macOS/BSD, and Windows; it never fixes another live process holding that port. In automated tests, **binding port `0`** avoids fixed-port collisions cleanly.

### 12.8. What Happens When a Process Crashes?

The OS closes **socket handles belonging to the dead process**, yet:

- Child processes may still hold **inherited descriptors** keeping the socket open.
- Network peers may **not notice immediately** across silent drops/NATs.
- Already-committed side effects **do not roll back**.
- Remote peers linger until protocol/keepalive timeouts fire.

The OS cleans up **one dead process**, never an entire distributed workflow.

### 12.9. TCP Keepalive vs. Application Heartbeats

**TCP keepalive** (when enabled) sends OS-level probes after long idle windows (often minutes/hours by default) to detect dead peers. It neither catches sub-second hangs nor verifies the remote application handler isn't deadlocked.

**Application heartbeats** let protocols verify active app liveness on tighter business deadlines—though remember a single dropped heartbeat still doesn't guarantee a peer crashed.

### 12.10. Shared File Descriptors Across `fork` Delay EOF

On POSIX, `dup` and `fork` copy descriptors pointing to the **same kernel socket**. If parent exits while an unclosed child still holds a copy of that listening or connected FD, **the port stays bound and peers never receive EOF**. Always close unused ends immediately after `fork` and audit all FD owners when debugging.

### 12.11. TCP EOF Is Not Valid Framed Message Completion

In length-prefixed framing, if the header declares `N=100` and `recv` hits `b""` at byte 60, `recv_exact(100)` must flag a **truncated message** rather than accepting 60 bytes silently.

EOF **right between complete frames** can close a multi-message stream cleanly; EOF **mid-header or mid-payload** is always an error—distinguishable only because your parser tracks **protocol state**.

## 13. Operating System, IP Routing, DNS, NAT, and Firewalls

### 13.1. Sockets Sit at the App–Kernel Boundary

Common stack model:

~~~mermaid
flowchart TD
    A["Application: HTTP, RPC, DB protocol"]
    B["Optional Security: TLS"]
    C["Transport: TCP or UDP/QUIC"]
    D["Network: IP and routing"]
    E["Link: Ethernet / Wi-Fi / ..."]
    F["Physical medium / NIC"]
    A <--> B
    B <--> C
    C <--> D
    D <--> E
    E <--> F
~~~

For HTTP/3, QUIC bundles transport and TLS 1.3 atop UDP rather than stacking TLS on TCP. Always remember the **socket API bridges user code to kernel transport**, while actual delivery spans all lower layers.

### 13.2. Same Host vs. Remote Host

Connections from `127.0.0.1:53124` to `127.0.0.1:9011` stay inside the **loopback interface**. Across separate machines:

~~~text
Client 192.0.2.10:53211
       |
       v
IP routing / LAN / Internet / firewall
       |
       v
Server 198.51.100.20:443
~~~

Both addresses are documentation-only examples. Live paths require routable IPs, valid routes, open firewall policies, proper server binds, active listeners, and matching protocols.

### 13.3. Layered Failure Attribution Table

| Observed Symptom | Plausible Causes (Do Not Jump to Conclusions) |
| --- | --- |
| DNS lookup failed | Misspelled hostname, broken resolver, DNS outage |
| `connect` refused | No listener on IP/port/namespace, or active firewall reject |
| `connect` timeout | Silent packet drop, firewall, routing hole, overloaded peer, bad deadline |
| TLS certificate error | Wrong hostname, untrusted CA chain, clock skew, wrong endpoint |
| TCP connects, request times out | Server stuck/not reading, framing mismatch, backlog/worker saturation |
| `recv` EOF | Peer orderly write close after draining bytes |
| Connection reset | Transport aborted (`RST`); check transaction IDs before assuming unexecuted |
| HTTP 500 | App/proxy server error; TCP transport worked cleanly |
| HTTP 404 | Unknown HTTP route/resource; not a socket bug |

**Isolate the failing layer** instead of cranking timeouts up everywhere—raising TCP `backlog` never fixes HTTP 404.

### 13.4. NAT Translates Addresses/Ports—It Is Not Encryption

**NAT** rewrites source/destination IP and port fields across network boundaries (so a server observes a **translated public IP/port** rather than the client's private LAN IP).

NAT provides **zero authentication or payload encryption**. Exposing an internal service publicly requires **port forwarding, firewall rules, reverse proxies, or overlays**—binding `0.0.0.0` inside a container never opens your home router automatically.

### 13.5. Firewalls and Listeners

A healthy listening socket still fails connections when a firewall:

- Permits loopback yet drops external interfaces.
- Filters by source IP, destination port, or connection state.
- Silently drops (`timeout`) vs. actively rejects (`refused`).

**Never disable firewalls wholesale** just to make a demo work—use `127.0.0.1` locally or narrowly scoped minimal rules.

### 13.6. DNS Often Returns Multiple Addresses

`getaddrinfo` returns sorted IPv4 and IPv6 addresses. Robust clients try fallback candidates cleanly (e.g., **Happy Eyeballs**) within deadlines.

Even then: `getaddrinfo` success does not guarantee TCP `connect`; `connect` success does not guarantee TLS validity; valid TLS does not guarantee user authorization.

### 13.7. Container Network Namespaces

On Linux, each **network namespace** has its own interfaces, routing table, sockets, and `127.0.0.1` loopback:

~~~text
Container A: 127.0.0.1 → namespace A's loopback
Container B: 127.0.0.1 → namespace B's loopback
Host:        127.0.0.1 → host namespace loopback
~~~

Container A connecting to `127.0.0.1:8000` hits **only Container A**, never Container B—even on the same physical machine—unless configured to share namespaces or connect over the container bridge network.

### 13.8. IPs and Connections Change Over Time

Deployments rotate server IPs, NAT mappings expire, load balancers rebalance backends, and containers restart. Never treat **cached IP/port tuples** as permanent service identity.

Combine **service discovery, sensible DNS TTL handling, health-checked connection pools, bounded retries, and TLS hostname verification**, closing stale failed connections rather than clinging to them indefinitely.

## 14. Socket Security: Endpoints, Authentication, TLS, and Untrusted Inputs

### 14.1. Connected TCP Sockets Are Not Secure

Plain TCP offers **zero confidentiality, integrity against attackers, authentication, authorization, or availability protection**—network observers/attackers can read or tamper with cleartext streams.

Distinguish all five security pillars:

- **Confidentiality:** unauthorized parties cannot read payloads.
- **Integrity:** tampering is detected cryptographically.
- **Authentication:** peer identity is verified cryptographically.
- **Authorization:** verified caller holds permission for that action.
- **Availability:** resilience against overload and abuse.

A TCP 3-way handshake satisfies **none of those five**.

### 14.2. TLS Sits Between Application and Transport

**TLS (Transport Layer Security)** secures TCP streams (as in HTTPS):

~~~mermaid
flowchart TD
    A["Application: HTTP / DB protocol / RPC"]
    B["TLS: authentication, key exchange, encryption, integrity"]
    C["TCP: reliable ordered byte stream"]
    D["IP / routing / network"]
    A <--> B
    B <--> C
    C <--> D
~~~

TLS authenticates servers via trusted CA chains and hostname matching while encrypting session data (though wire IP metadata and traffic sizes/timing remain observable).

Critically, **TLS does not turn TCP into an exactly-once business queue**, nor do TLS record borders serve as app message delimiters.

### 14.3. Baseline Secure Python TLS Client

~~~python
# Illustrative TLS handshake to a public hostname.
# No network calls executed during authoring.
import socket
import ssl

hostname = "example.com"
context = ssl.create_default_context()

with socket.create_connection((hostname, 443), timeout=5.0) as raw:
    with context.wrap_socket(raw, server_hostname=hostname) as secured:
        print("TLS version:", secured.version())
        # Sending HTTP still requires writing valid HTTP request bytes.
~~~

`ssl.create_default_context()` enables **certificate chain and hostname verification** against the system trust store, and `server_hostname=hostname` populates SNI and checks the target hostname.

Never disable `check_hostname` or set `CERT_NONE` in production to silence certificate errors.

### 14.4. TLS Server Auth Is Not Client Authorization

Successfully verifying `api.example.com`'s certificate only authenticates the *server*—it tells the server nothing about which user is allowed to read private records.

Servers still verify **client identity and permissions** via session tokens, OAuth/OIDC, or mutual TLS (**mTLS**) mapped to explicit roles. Even binding loopback `127.0.0.1` is not immune on shared multi-user hosts; use OS permissions (`AF_UNIX` permissions, Windows ACLs) and real auth whenever boundaries matter.

### 14.5. Input Validation Is Mandatory

Authenticated peers can still send malformed or hostile payloads if buggy or compromised:

1. Cap **header and payload sizes** before allocating buffers.
2. Validate character encoding and schema strictly.
3. Validate **exact types and numeric bounds** (reject negatives, overflows, unexpected `null`).
4. Cap nesting depth on nested structures like JSON.
5. Never concatenate untrusted inputs into **shell commands or SQL strings**.
6. Check object-level permissions per authenticated caller.

Length-prefix framing **never prevents injection attacks**; it only isolates message bytes.

### 14.6. Never Deserialize Untrusted Objects from the Network

In Python, `pickle.loads` executes arbitrary code from crafted payloads. **Never pass untrusted socket bytes to `pickle`.**

Use schema-validated **JSON, bounded Protobuf, or strict custom binary codecs**, always paired with resource limits and validation.

### 14.7. Slow Clients and Denial of Service

Clients can open thousands of idle sockets, advertise huge valid lengths and trickle **1 byte per second**, send near-max complex JSON to spike CPU/GC, or stop reading replies to bloat server send buffers.

Enforce **connection quotas, per-stage deadlines, total request deadlines, memory budgets, backpressure, CPU limits, and rate limits**. Setting `settimeout(5)` per `recv` alone fails against slow-drip peers sending 1 byte every 4 seconds.

### 14.8. Enforce End-to-End Request Deadlines

A full request spans:

~~~text
DNS resolution
  → TCP connect
  → TLS handshake
  → send request
  → wait response headers
  → read response body
  → parse / verify
~~~

Individual step timeouts can sum far above an overall latency SLA unless you pass a **shrinking remaining-time budget** measured on a monotonic clock across stages.

### 14.9. Retries Can Amplify Load and Create Duplicates

Simultaneous retries against an overloaded server cause **retry storms**. Bound retries carefully:

- Retry only eligible transient failures.
- Use **exponential backoff + jitter**.
- Cap retry attempts and overall deadline.
- Require **idempotency** (or status verification) before retrying side effects.

Remember TCP retransmissions repair wire drops automatically—they are **never equivalent to re-invoking a non-idempotent HTTP `POST`**.

### 14.10. Securing Local-Host Sockets

When sockets stay strictly local:

- TCP loopback: restrict local firewall/auth; never assume `localhost` equals authenticated.
- `AF_UNIX` pathnames: lock down directory/file permissions and inspect peer credentials where supported.
- Windows named pipes: configure strict **security descriptors/ACLs**.
- Descriptor passing: constrain exactly which peers receive handles and track lifetimes.

Treat **localhost** carefully whenever multiple users, containers, or untrusted local processes coexist.

## 15. From Raw Sockets to HTTP, Databases, RPC, and Message Queues

### 15.1. HTTP Runs Over Transport—A Socket Is Not HTTP

A TCP server accepting bytes on port 8080 is **not an HTTP server** until it speaks HTTP request lines, headers, framing (`Content-Length`/chunked), methods, status codes, and connection reuse rules.

Likewise, returning `b"OK"` on TCP 443 is not HTTPS—**HTTPS** requires TLS wrapping HTTP properly.

### 15.2. HTTP/1.1, HTTP/2, and HTTP/3

| Protocol | Typical Transport | Connection Characteristics |
| --- | --- | --- |
| HTTP/1.1 | TCP (+ TLS for HTTPS) | Persistent connections; text/chunked HTTP framing |
| HTTP/2 | TCP + TLS | Multiplexes multiple HTTP streams over one TCP connection |
| HTTP/3 | QUIC over UDP | Independent QUIC streams with integrated TLS security |

In HTTP/2, multiplexing still suffers single-TCP **transport HOL blocking** on lost packets. HTTP/3 builds on QUIC to isolate stream drops—never dismiss HTTP/3 as unreliable just because QUIC rides on UDP.

### 15.3. One HTTP Request ≠ One TCP Packet

A single HTTP request can span **multiple TCP segments**, require **multiple server `recv` calls**, share one persistent TCP connection with dozens of requests, and receive chunked responses. Packet counts in captures never equal HTTP request counts 1-to-1.

### 15.4. WebSockets and Bidirectional Framing

**WebSocket** upgrades an HTTP connection to provide **framed bidirectional messages** (`ping`/`pong`, control frames, close codes) above TCP/TLS—still requiring authentication, message caps, backpressure, and reconnect logic. Calling raw `socket.sendall(b"hello")` against a WebSocket port fails handshake validation immediately.

### 15.5. RPC: Remote Calls Over Network Protocols

An RPC framework lets code look local:

~~~text
result = remote_service.calculate(a=2, b=3)
~~~

while underneath it performs:

~~~mermaid
sequenceDiagram
    participant A as Client process
    participant T as Transport / IPC
    participant B as Server process
    A->>A: Encode request + request ID
    A->>T: Send framed request
    T->>B: Deliver bytes/frames
    B->>B: Parse, validate, authorize, execute
    B->>T: Send response/error
    T->>A: Deliver response
    A->>A: Decode, match request ID, return result
~~~

**The RPC trap:** syntax looks like a local call while hiding **network latency, partial failure, timeouts, retries, crashes, and schema drift**. Never treat `remote_call()` as synchronous local atomicity.

### 15.6. Database Connections

Database drivers run over TCP or Unix domain sockets plus complex app protocols for auth, queries, transactions, prepared statements, and row framing:

~~~text
Application process
    |
    +---- DB driver / connection pool
               |
               +---- TCP or Unix domain socket
                           |
                           v
                     Database server
~~~

Calling `cursor.execute(...)` serializes protocol frames rather than writing SQL directly into DB RAM. Dropping TCP mid-commit leaves **committed DB changes intact** even if the client missed the reply—rely on **transactions, idempotency, and parameterized queries** (never string-interpolated SQL).

### 15.7. Connection Pooling

Creating TCP + TLS + DB sessions on every query is expensive. **Connection pools** reuse established connections across requests, provided you manage:

- Bounded **pool size** and caller wait queues.
- Idle timeouts and health checks across proxy/NAT drops.
- Resetting **transaction/session state** cleanly between checkouts.
- Avoiding gigantic pools that crush DB locks, RAM, and CPU.

A 100-connection pool does not let a database run **100 CPU-bound queries at peak speed simultaneously**.

### 15.8. Message Brokers vs. Raw Sockets

Raw TCP moves ephemeral bytes while open. A **message broker** adds:

- Configurable durable disk persistence.
- Fan-out across multiple consumers.
- Explicit consumer ACKs, redeliveries, and retry policies.
- Topics/partitions and scoped ordering.
- Dead-letter queues, retention, and ACLs.

None of those exist in raw TCP: if a TCP server crashes right after `recv` before writing to disk, those bytes vanish permanently. Even with brokers, understand **delivery semantics** and pair consumers with **idempotency** rather than assuming ACKs guarantee exactly-once side effects automatically.

### 15.9. Versioned Application Protocol Contracts

Extending our length-prefixed framing with structured JSON metadata:

~~~json
{
  "version": 1,
  "request_id": "req-001",
  "type": "calculate",
  "payload": {"a": 2, "b": 3}
}
~~~

Key fields:
- `version`: governs schema compatibility.
- `request_id`: matches replies and enables tracing/dedup.
- `type`: selects handler behavior.
- `payload`: typed command arguments.

Even here, `request_id` alone does not achieve idempotency unless the server **stores and checks request outcomes durably** inside atomic transactions.

### 15.10. Recognizing Commit vs. ACK Boundaries

Classic distributed failure:

~~~text
Client sends request.
Server updates DB and commits.
Server crashes before sending response.
Client times out with unknown outcome.
~~~

No socket call can "ask TCP whether the DB committed." Build **status-lookup APIs, transaction IDs, idempotency keys, or compensating workflows**—connecting socket engineering directly to **distributed invariants under uncertainty**.

### 15.11. Modularizing Transport, Framing, and Business Logic

Clean testable layout:

~~~text
network/
  transport.py      # connect, raw send/recv bytes, timeouts
  framing.py        # length-prefix encode/decode
  protocol.py       # parse/validate requests and responses
  handler.py        # business logic and domain errors
  server.py         # accept loop, worker caps, lifecycle
  client.py         # deadlines, retries/idempotency, request IDs
~~~

This is an **illustrative architecture** (not files to create here). Separating layers lets you unit-test `framing` over synthetic byte chunks **without opening any socket**, test `handler` directly, and run clean two-process integration tests.

### 15.12. When Should You Roll Your Own Protocol?

Designing a small protocol is great for **learning**. In production, evaluate **HTTP/gRPC, maintained protocol libraries, standard TLS, and message brokers** before hand-rolling framing, retries, auth, and versioning.

Custom wire protocols make sense for constrained embedded targets, specialized real-time streams, or legacy interop—paired strictly with **specs, versioning, fuzz tests, resource caps, and threat models**.

## 16. Diagnosing Connections, Testing Protocols, and Pitfalls

### 16.1. Layer-by-Layer Diagnostic Sequence

When two processes fail to communicate, walk sequentially:

1. **Process alive?** Did the server actually start cleanly?
2. **Where is it listening?** IPv4/IPv6, loopback vs. wildcard, port, network namespace?
3. **Which target address did the client dial?** `localhost`, LAN IP, DNS hostname, or Unix socket?
4. **Did TCP `connect` succeed?** If not: DNS failure, refused, timeout, or permissions?
5. **If connected, did the server `accept` and read?**
6. **Do transports/protocols match?** TCP vs. UDP; raw socket vs. TLS/HTTP?
7. **Is framing right?** Header width, length units, endianness, EOF, UTF-8?
8. **Did validation or auth reject the request?**
9. **Are both sides deadlocked waiting on each other?**
10. **Are backpressure queues full or deadlines expiring?**
11. **For business errors, what did the DB/queue commit or ACK?**
12. **Do logs/traces match the right `request_id` and timestamp?**

Remember **upper-layer errors ride cleanly inside healthy TCP sockets**—HTTP 403 does not break TCP.

### 16.2. Common Errors and What to Check Next

| Observation | Jump-to-Conclusion Mistake | Check Instead |
| --- | --- | --- |
| `ConnectionRefusedError` | "The Internet is down" | Is server running & listening on that IP/port/namespace? |
| `socket.timeout` on connect | "Server process crashed" | Firewall drops, routing, reachability, peer load, DNS |
| `recv` returns `b""` on TCP | "Network sent zero bytes" | Inbound EOF after peer close; was current frame complete? |
| `recv` returns partial bytes | "TCP dropped my message" | Stream chunking is normal; keep reading per framing |
| `sendall` returns cleanly | "Server committed DB" | Application-level response/commit confirmation |
| `BrokenPipeError` / reset | "Request never ran" | Peer may have executed and reset; check ID/status |
| `bind` address-in-use | "`TIME_WAIT` broke everything" | Active listener, child holding FD, OS binding rules |
| Connected, server silent | "TCP is broken" | Server blocked reading, protocol deadlock, worker queue |
| One `recv` holds 2 messages | "TCP corrupted data" | Add frame splitting and leftover buffer handling |
| Random JSON parse errors | "Client emitted invalid JSON" | Are you calling `json.loads` on unframed `recv` slices? |
| UDP gets zero reply | "UDP `sendto` failed" | Server bound/listening, drops, timeouts, firewall, protocol |
| Low CPU, slow API | "Buy faster CPU" | Network RTT, DB, worker queue, backpressure, disk I/O |
| Too many connections | "Just raise `listen(backlog)`" | Connection caps, idle timeouts, worker pools, DoS limits |
| `localhost` fails in Docker | "Wrong port number" | Separate container network namespaces vs. host loopback |
| TLS cert verification fails | "Disable cert checks" | Hostname mismatch, CA chain, clock skew, target endpoint |

### 16.3. Conceptual Observability Toolkit

With proper authorization, operators inspect:

- **Socket/connection lists:** e.g., `ss` on Linux or OS equivalents showing listeners and `ESTABLISHED`/`TIME_WAIT` states.
- **Process-to-socket mapping:** e.g., `lsof` or OS process monitors identifying which PID/children own handles.
- **DNS lookups:** confirming exact records returned to the client resolver.
- **Packet captures:** viewing SYN/FIN/RST, retransmissions, and timing (remember **TLS encrypts payloads** and NIC offloads skew host views).
- **App logs & tracing:** correlating `request_id`, parse time, DB wait, and commit status.
- **Metrics:** open connections, accept rate, byte counters, queue depth, timeouts, error counts, P95/P99 latency.

Keep sensitive secrets and tokens out of logs, and never expect packet captures alone to reveal **whether a DB committed**.

### 16.4. Classic Protocol Deadlock

~~~text
Client: sendall("REQUEST") → recv() waits for response until EOF.
Server: recv() loops until EOF → then builds response.
~~~

Unless the client closes its write side (`SHUT_WR`) or sends explicit length/delimiter framing, both wait forever in `ESTABLISHED` state. Always enforce framing/half-close plus deadlines.

### 16.5. Classic Partial-Send Bug

Broken:

~~~python
# Contract bug if return count is ignored:
sock.send(payload)
# Assumes entire payload was transmitted.
~~~

On blocking/nonblocking stream sockets, `send` can transmit only part of the data. You need:

~~~python
sock.sendall(payload)
~~~

when using a **blocking socket** and relying on Python's send-all contract; or manage **offsets/outgoing buffers** yourself when using nonblocking I/O. If sending from multiple threads, ensure **headers/payloads never interleave** contrary to the protocol.

### 16.6. Classic Partial-Recv Bug

Broken:

~~~python
# Broken assumption: 4 header bytes arrive in one recv.
header = sock.recv(4)
length = int.from_bytes(header, "big")
~~~

If `recv(4)` returns 1–3 bytes, `length` decodes garbage. Always call **`recv_exact(sock, 4)`** first.

### 16.7. Never Use `time.sleep` to "Wait for Networking"

Flaky test pattern:

~~~python
start_server_in_background()
time.sleep(0.5)
run_client()
~~~

Fixed sleeps race on busy machines and CI pipelines. Bind port `0`, publish the bound port via an in-process synchronization event once listening, and wait on readiness with a bounded deadline.

### 16.8. Unit-Testing Framing Without Real Sockets

Because `recv_exact` only calls `.recv(n)`, test chunk splits deterministically in memory:

~~~python
class FakeSocket:
    def __init__(self, chunks: list[bytes]):
        self.chunks = list(chunks)

    def recv(self, max_bytes: int) -> bytes:
        if not self.chunks:
            return b""  # Simulate EOF.
        chunk = self.chunks.pop(0)
        if len(chunk) <= max_bytes:
            return chunk
        self.chunks.insert(0, chunk[max_bytes:])
        return chunk[:max_bytes]


# Uses recv_exact defined in Section 7.
assert recv_exact(FakeSocket([b"A", b"B", b"C"]), 3) == b"ABC"
assert recv_exact(FakeSocket([b"ABC"]), 3) == b"ABC"

try:
    recv_exact(FakeSocket([b"A"]), 3)
except ConnectionError:
    pass
else:
    raise AssertionError("Should detect truncated frame")
~~~

This tests **framing logic deterministically** (though it does not replace integration tests for timing, kernel buffers, and real sockets).

### 16.9. Length-Prefixed Protocol Test Matrix

| Test Case | Input / Scenario | Expected Result |
| --- | --- | --- |
| Split header | 4 header bytes arrive across 4 `recv` calls | Parser assembles all 4 before unpacking |
| Split payload | `N` bytes arrive in tiny slices | Parser reassembles full payload cleanly |
| Coalesced frames | Two back-to-back frames in one chunk | Emits both distinct frames cleanly |
| EOF before header | Close cleanly on frame boundary | Clean termination distinguished from mid-frame error |
| EOF mid-payload | Header `N`, only `M < N` bytes before EOF | Raises truncated-frame error |
| Oversized length | `N > MAX_FRAME` | Rejected **before allocating or reading `N` bytes** |
| Empty payload | `N = 0` | Handled consistently per schema without EOF confusion |
| Invalid UTF-8 | Bad byte sequences | Clean validation error, server stays healthy |
| Bad schema JSON | Missing `op`, wrong type, out-of-range | Clean protocol validation error |
| Slow-drip peer | Valid header, 1 byte/sec | Overall frame deadline triggers cancellation |
| Non-reading client | Server emits large replies | Backpressure/bounded queues prevent OOM |
| Mid-send reset | Partial request sent before reset | Caller avoids blind duplicate retries |
| Slow + fast clients | Concurrent mixed speeds | Slow client never stalls server for others |
| Server restart | Rebinding listener | Clean port/handle cleanup |
| Unauthorized caller | Missing/bad credentials | Rejected without leaking sensitive data |

Passing **split-chunk unit tests** catches bugs that "100 lucky localhost runs" completely hide.

### 16.10. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Two local processes share local variables." | Private virtual address spaces; use explicit IPC/shared memory. |
| "Socket means TCP." | Sockets span TCP, UDP, `AF_UNIX`, and more. |
| "Sockets always use IP and port." | `AF_UNIX` uses pathnames/namespaces without IPs. |
| "Port 8080 identifies one process forever." | Processes open many sockets; ports get reassigned. |
| "`0.0.0.0` is what clients connect to." | Server wildcard bind; clients connect to a routable host IP. |
| "`127.0.0.1` reaches any LAN host." | Reaches only the current network namespace's loopback. |
| "TCP `connect` proves server ran my request." | Proves transport handshake only. |
| "`listen(5)` caps lifetime clients to 5." | Caps pending accept queue only. |
| "One TCP `send` equals one `recv`." | TCP is an unframed byte stream. |
| "`recv(n)` waits for all `n` bytes." | Returns up to `n`; loop per framing. |
| "Short `recv` means TCP lost packets." | Normal stream chunking behavior. |
| "`sendall` finished means DB committed." | Need application-layer commit response. |
| "`b''` is always EOF on every socket." | Valid 0-byte datagram on UDP. |
| "UDP `connect` performs a handshake." | Sets default peer/filter only. |
| "UDP datagrams arrive in order." | No ordering or delivery guarantee. |
| "UDP is faster than TCP everywhere." | Depends on upper protocol, loss, workload, and RTT. |
| "`socketpair` connects across the Internet." | Local kernel IPC only. |
| "`AF_UNIX` always beats TCP loopback." | Benchmark your workload and OS before assuming. |
| "Thread-per-client scales infinitely." | Threads, FDs, RAM, and context switches hit walls. |
| "Nonblocking sockets give you an event loop." | Requires readiness/completion polling and state machines. |
| "Readable event guarantees non-empty bytes." | Can signal EOF or pending socket error. |
| "`asyncio` runs Python across CPU cores." | Single-thread I/O concurrency, not CPU parallelism. |
| "Unbounded queues solve slow receivers." | Causes OOM crashes; use bounded queues & backpressure. |
| "`close()` proves peer read everything." | Local handle release only; check app ACKs. |
| "`TIME_WAIT` means FD leak in my app." | Kernel TCP teardown state after close. |
| "TCP keepalive proves app health." | Coarse dead-peer timer only, not app liveness. |
| "Raw TCP encrypts and authenticates." | Add TLS and authentication explicitly. |
| "TLS gives JSON message framing." | TLS stream APIs remain unframed streams. |
| "Valid server TLS cert authorizes the client." | Server authentication ≠ client authorization. |
| "Sending JSON over TCP gives exactly-once." | Needs idempotency keys, DB constraints, status APIs. |
| "HTTP 404/500 means TCP broke." | Application HTTP status over working TCP. |
| "Container `localhost` reaches sibling containers." | Isolated network namespaces have separate loopbacks. |
| "NAT encrypts like TLS." | NAT translates addresses/ports only. |
| "Packet captures show DB commits." | Need app/DB logs and durable commit state. |

### 16.11. Ten-Point Socket Code Review Checklist

1. **Clear endpoints:** right family, IP/path, port, and network namespace?
2. **Explicit protocol:** TCP/UDP/`AF_UNIX`, framing, encoding?
3. **Correct partial I/O:** loops for `recv`/`send`, would-block, and EOF?
4. **Resource caps:** payload size, connection limits, queue memory, workers?
5. **Timeouts/deadlines:** connect, read, write, and end-to-end budget?
6. **Security:** minimal bind, TLS, auth, authorization, strict validation?
7. **Side-effect boundaries:** does reply mean accepted or durably committed?
8. **Retry/idempotency:** safe against dropped responses?
9. **Lifecycle hygiene:** clean closes, half-closes, child FD cleanup?
10. **Adversarial tests:** split reads, loss/resets, slow peers, multi-client bursts, restarts?

A simple protocol with **clear contracts and thorough boundary tests** outperforms a "clever" unframed optimization every time.

## 17. Guided Practice Exercises and Solutions

### Exercise 1 — Do Two Processes Share Variables?

**Prompt:** Process A sets `counter = 10`; Process B sets `counter = 10`. A runs `counter += 1`. Does `counter` in B automatically become 11?

**Answer:** **No.** Under isolated virtual address spaces, two variables are separate objects. A must **send a message** via IPC, synchronized shared memory, or sockets. To increment exactly once per request, add **protocol framing and deduplication**.

### Exercise 2 — Picking Socket Types

**Prompt:** Match each need:
1. Ordered IPv4 byte stream between two machines.
2. Independent IPv4 datagrams.
3. Local service on a Unix-like host needing no IP.

**Suggested Answer:**
1. `socket(AF_INET, SOCK_STREAM)` (typically TCP).
2. `socket(AF_INET, SOCK_DGRAM)` (typically UDP).
3. `socket(AF_UNIX, SOCK_STREAM)` with proper pathname permissions.

Socket type is only step one—still define **addresses, framing, and access control**.

### Exercise 3 — `0.0.0.0` vs. `127.0.0.1`

**Prompt:** Server binds `("0.0.0.0", 9000)`. Should a local client connect to `0.0.0.0:9000` or `127.0.0.1:9000`? How should the server bind to block remote hosts?

**Answer:** Connect to a **routable local destination**, typically `127.0.0.1:9000`. `0.0.0.0` is a **wildcard server bind**, not a client target address. To restrict to local IPv4 loopback, **bind `127.0.0.1`** while keeping local trust boundaries in mind.

### Exercise 4 — Binding Port `0`

**Prompt:** Why do integration tests use `listener.bind(("127.0.0.1", 0))`?

**Answer:** To let the OS choose a free ephemeral port dynamically, avoiding collisions. Query `listener.getsockname()[1]` **while keeping the listener open** and pass that port to the client—closing and rebinding risks a port race.

### Exercise 5 — Listening Socket vs. Connected Socket

**Prompt:** After calling `bind` and `listen`, the server runs:

~~~python
conn, peer = listener.accept()
~~~

To read payloads from this client afterward, should you call `listener.recv(100)` or `conn.recv(100)`?

**Answer:** **`conn.recv(100)`**. `listener` handles waiting for **new connections**, whereas `conn` is the accepted connected socket for exchanging bytes with the peer. One listener can coexist concurrently with **many accepted `conn` sockets**.

### Exercise 6 — `send` Boundaries Are Lost on TCP

**Prompt:** A writes `b"ABC"` then `b"DEF"` on one TCP connection. B calls `recv(6)`. Is B guaranteed to get `b"ABCDEF"` in one call?

**Answer:** No. `recv(6)` may return fewer bytes such as `b"AB"`. Looping reads delivers the full ordered stream while discarding original write splits. To preserve two messages, add **length prefixes or escaped delimiters**.

### Exercise 7 — Writing an Exact-Read Loop

**Prompt:** Implement `read_n(sock, n)` reading exact `n` bytes from TCP or erroring on premature EOF.

**Answer:**

~~~python
def read_n(sock, n: int) -> bytes:
    if n < 0:
        raise ValueError("n < 0")
    chunks = []
    remaining = n

    while remaining > 0:
        part = sock.recv(remaining)
        if part == b"":
            raise ConnectionError("EOF before n bytes")
        chunks.append(part)
        remaining -= len(part)

    return b"".join(chunks)
~~~

Designed for **blocking sockets** under caller deadlines (`n=0` validly returns `b""`).

### Exercise 8 — Decoding a Length Header

**Prompt:** A frame starts with 4 big-endian bytes `00 00 04 00` (hex). How long is the payload?

**Solution:** \(\texttt{0x00000400}=4\times 256=1024\) bytes. Read **exact 4 header bytes**, then **exact 1024 payload bytes** rather than calling `recv(1028)` once.

### Exercise 9 — UTF-8 Byte Length

**Prompt:** In Python:

~~~python
text = "á"
wire = text.encode("utf-8")
~~~

Should a length-prefix header record `len(text)` or `len(wire)` if length represents **byte length**?

**Answer:** Use `len(wire)`. For standard `"á"`, `len(text) == 1` while `len(wire) == 2`. A single `recv` call can split across two UTF-8 bytes; therefore **read the complete frame before decoding**.

### Exercise 10 — Mid-Frame EOF

**Prompt:** A header declares 200 payload bytes. After reading 70 bytes, `recv` returns `b""`. Should the server parse those 70 bytes as valid?

**Answer:** **No.** It is a **truncated frame** requiring an error/abort per contract. EOF is valid only at clean frame boundaries when allowed by the protocol.

### Exercise 11 — Solving Deadlocks with Half-Close

**Prompt:** A server reads until EOF before replying; the client calls `sendall(req)` and then `recv()`. How does the client avoid deadlock on one connection?

**Answer:** Call **`shutdown(socket.SHUT_WR)`** after sending the request so the server sees inbound EOF and responds while the client continues reading. For multi-request connections, use explicit **framing** instead of EOF.

### Exercise 12 — TCP EOF vs. Empty UDP Datagram

**Prompt:** Does UDP `sock.recvfrom(4096)` returning `(b"", peer)` mean the same thing as TCP `conn.recv(4096)` returning `b""`?

**Answer:** No. TCP `b""` signals **inbound stream EOF**; UDP `b""` is a valid **zero-byte datagram**, not connection close.

### Exercise 13 — UDP Ordering and Retries

**Prompt:** Client sends datagrams 1, 2, 3; server sees 1, 3, 2. Did the OS break UDP's contract?

**Answer:** No. UDP makes no ordering or delivery promises. Reliable ordered messaging requires building **sequence numbers, ACKs, retries, reorder buffers, and congestion control**, or using TCP/QUIC.

### Exercise 14 — UDP `connect`

**Prompt:** A UDP socket calls `connect(("127.0.0.1", 9012))` without error. Does that confirm a UDP server answered on 9012?

**Answer:** No. UDP `connect` only stores a default peer and filter locally without performing any handshake; only an actual application reply datagram proves the server processed it.

### Exercise 15 — `AF_UNIX` vs. TCP Loopback

**Prompt:** Two local programs on Unix need IPC without public IPs. Compare `AF_UNIX` vs. TCP loopback.

**Suggested Answer:** `AF_UNIX` stream sockets support filesystem permissions, peer credentials, and FD passing without IP/ports; TCP loopback keeps standard IP/port APIs portable across OSes and easy to distribute across hosts later. Both require explicit framing, caps, lifecycle cleanup, and access controls.

### Exercise 16 — Unclosed `socketpair` FDs After `fork`

**Prompt:** After `fork`, both parent and child keep both FDs of `socketpair` open. What breaks?

**Answer:** Extra open handles **delay EOF/close detection**, leak descriptors, and blur ownership. Always close the unused end immediately in both parent and child, and reap children with `waitpid`.

### Exercise 17 — Silent Client Blocking a Sequential Server

**Prompt:** A single-threaded server accepts client A, calls `recv()`, and A sends nothing. Why does client B stall?

**Answer:** The server thread **blocks inside A's `recv()`** instead of returning to `accept()` B from the queue. Fix with **bounded worker pools, nonblocking I/O/`selectors`/`asyncio`, timeouts, and idle caps**.

### Exercise 18 — Unbounded Queue Growth

**Prompt:** Producer emits 30,000 msgs/s; socket sends 8,000 msgs/s into an unbounded queue. After 10 s at steady rates, how many messages pile up, and how much memory do 200-byte payloads consume?

**Solution:**

\[
\Delta q=(30{,}000-8{,}000)\times10
=220{,}000\text{ messages.}
\]

\[
\text{Payload bytes}
=220{,}000\times200
=44{,}000{,}000\text{ bytes}\approx44\ \mathrm{MB.}
\]

Excluding object/queue overhead, RAM climbs monotonically until OOM—add **bounded queues, backpressure, shedding, or durable spills**.

### Exercise 19 — Bandwidth–Delay Product

**Prompt:** Effective bandwidth 100 Mbit/s, RTT 100 ms. Compute BDP in bytes. Can a 10,000-byte in-flight cap fill the pipe?

**Solution:**

\[
\mathrm{BDP}
=\frac{100{,}000{,}000}{8}\times0.1
=1{,}250{,}000\text{ bytes.}
\]

10,000 bytes is **125x smaller** than BDP, capping utilization severely in this model unless transport allows larger windows (`cwnd`/`rwnd`).

### Exercise 20 — Skipping TLS on Port 443

**Prompt:** Client calls `socket.create_connection(("example.com", 443))` and writes raw `b"GET / HTTP/1.1..."` with no TLS handshake. Will an HTTPS server process it?

**Answer:** **No.** Port 443 expects a **TLS handshake** first. Wrap the socket with proper certificate and hostname verification (`ssl.create_default_context()`) before sending HTTP.

### Exercise 21 — `localhost` Across Containers

**Prompt:** Service B binds `127.0.0.1:8000` inside Container B. Client in Container A connects to `127.0.0.1:8000` on the same physical host and gets refused. Why?

**Answer:** `127.0.0.1` in Container A resolves to **Container A's own network namespace loopback**, not B's. Use container network service addresses and bind B to an appropriate container interface cleanly.

### Exercise 22 — Retrying After Lost Response

**Prompt:** Client sends `create_order`, server commits DB, TCP resets before reply arrives, and client retries. What happens and how do you fix it?

**Answer:** Without protection, the server creates **a duplicate second order**. Use a **unique idempotency key** per logical request stored atomically alongside DB state, plus status-query support on timeout. TCP retransmissions never handle **application transaction uniqueness**.

### Exercise 23 — Attributing Errors by Layer

**Prompt:** Compare: (1) no listener -> connection refused; (2) TCP accepted, bad JSON schema -> server error JSON; (3) HTTP 404 received cleanly. Which show working TCP sockets?

**Answer:** **(2)** and **(3)** prove TCP sockets connected and carried payloads cleanly; only **(1)** is a TCP setup failure. Never call HTTP 404 or JSON schema errors "TCP connection refused."

### Exercise 24 — Designing a Fault-Tolerant Two-Process Job Protocol

**Prompt:** Process A submits 30-second compute jobs to Process B over TCP; retries must not duplicate jobs, and B can restart mid-job. Propose at least eight contract terms.

**Suggested Solution:**
1. **Endpoints & security:** configured address, TLS/auth across trust boundaries.
2. **Framing & encoding:** bounded length-prefix, UTF-8/JSON or strict binary schema.
3. **Protocol versioning:** handle schema evolution cleanly.
4. **Job/idempotency ID:** durable unique ID per logical job.
5. **Validation:** strict type/range/size checks before queueing.
6. **Status responses:** separate `accepted`, `running`, `completed`, `failed`.
7. **Durable persistence:** B persists job state and results by ID before confirming completion.
8. **Short timeouts + polling/callbacks:** A submits asynchronously rather than holding one TCP socket open 30+ seconds.
9. **Bounded retries + status lookup:** check job state by ID instead of blindly duplicating work.
10. **Concurrency & backpressure:** bounded worker pools and queues.
11. **Crash recovery:** resume or reconcile in-flight jobs safely after restart.
12. **Observability:** trace job IDs across logs, metrics, and failure tests.

A classic pattern uses **`submit(job_id, payload) -> accepted`** paired with **`get_status(job_id)`**. TCP holds open bytes during live streams—never durable state across restarts.

### 17.1. Quick Mental Check

Explain each symptom clearly without memorizing boilerplate:

- **"Client finished `sendall` and server stays silent."** Server might not be reading, stuck mid-frame, deadlocked waiting for EOF, busy in DB, queued behind overload, or failed at another layer—check protocol state and deadlines.
- **"Two programs on one machine cannot connect via localhost."** Check IP/port bind, IPv4 vs. IPv6, network namespaces, permissions, `listen` state, and matching protocol.
- **"UDP `recvfrom` returns `b''`."** Valid 0-byte datagram—not TCP EOF.
- **"TCP client missed reply, yet DB updated."** Committed transaction does not undo on socket drop—require idempotency and state checks.
- **"Single-threaded server stalls whenever one client stays silent."** Blocking socket I/O holds the thread—add timeouts, bounded workers, multiplexing, and backpressure.
- **"Twenty clients share one listening port."** Completely normal: one listener paired with twenty accepted sockets tracked by 4-tuples.

## 18. Summary and Design Rules

### 18.1. Ten Core Principles

**1 — Sockets are IPC endpoints, not exclusively TCP.** Family and type select TCP streams, UDP datagrams, `AF_UNIX`, etc.

**2 — Endpoints and processes are distinct.** One process holds many sockets; one listening port serves many connections; PIDs and ports are not durable domain keys.

**3 — TCP servers need both listeners and accepted sockets.** `socket -> bind -> listen -> accept` accepts connections; per-client `send`/`recv` runs on each **connected socket**.

**4 — TCP streams bytes without message boundaries.** `recv(n)` returns short chunks; `send` boundaries vanish. Applications must implement **framing**.

**5 — UDP preserves datagram boundaries without delivery/order guarantees.** Upper protocols like QUIC add reliability themselves; **raw UDP includes none automatically**.

**6 — Local IPC spans diverse tools.** Pipes, `AF_UNIX`, `socketpair`, and shared memory balance copies, permissions, framing, and synchronization differently.

**7 — Blocking vs. nonblocking shapes concurrency architecture.** Nonblocking demands event loops, state machines, and partial write buffers; threaded/process servers require strict pool and resource caps.

**8 — Never skip flow control and backpressure.** Slow readers bloat queues; use bounded buffers, deadlines, and producer throttling.

**9 — Transport success ≠ business commit.** `connect`, `sendall`, and TCP ACKs never prove DB persistence—add **idempotency and durable state**.

**10 — Security and operations span layers.** Raw sockets provide zero encryption or auth; integrate TLS, authorization, validation, resource caps, and tracing matching your threat model.

### 18.2. Quick Decision Table

| Requirement | Good Starting Point | Check Further |
| --- | --- | --- |
| Local host request/response IPC | `AF_UNIX` stream or TCP loopback | Permissions, framing, cleanup |
| Cross-host ordered reliable stream | TCP | Timeouts, framing, TLS |
| Small datagrams with custom retries | UDP | Loss, reordering, PMTU, anti-amplification |
| Many concurrent I/O-bound clients | Async I/O / selectors / bounded workers | Deadlines, backpressure, CPU offload |
| Huge zero-copy local transfers | Shared memory + synchronization | Locking, ownership, crash safety |
| Jobs surviving process B crashes | Durable broker or DB-backed job queue | ACKs, idempotency, retries, retention |
| Public web/API endpoints | Standard HTTP framework + TLS | Auth, rate limits, proxies/LBs |
| Database access | Official driver + connection pool | Transactions, pool bounds, reconnects |
| One-way stream ending at close | Framing or TCP half-close per spec | EOF vs. truncation, replies |

No row is universally safe automatically—always validate against OS, workload, security, and failure tests.

### 18.3. End-to-End Two-Process Protocol Checklist

1. Pick **transport and address family** (TCP, UDP, `AF_UNIX`).
2. Specify **endpoints** (IP/path, port, hostname, network namespace).
3. Define **wire bytes** (schema, encoding, version, endianness).
4. Define **framing** (fixed length, delimiter, length-prefix, grammar).
5. Enforce **size/depth caps** before allocation or parsing.
6. Handle **partial send/recv**, would-block, EOF, and truncated frames cleanly.
7. Separate **error classes** (DNS, connect, TLS, timeout, parse, auth, app, DB).
8. Lock down **security** (minimal bind, TLS/cert checks, auth, authorization).
9. Manage **concurrency** cleanly (pools/async, serialized single writer per socket).
10. Enforce **deadlines and backpressure** (bounded queues, no infinite hangs).
11. Define **ACK/commit levels** (`accepted` vs. `committed`, idempotency keys).
12. Manage **lifecycle** (clean close/half-close, FD cleanup, listener shutdown, restarts).
13. Test **adversarial failures** (1-byte chunks, mid-frame EOF, resets, overload, auth errors).
14. Instrument **observability** (`request_id`, sanitized logs, latency percentiles, queue depths).

### 18.4. Conclusion

A **socket** gives two processes an OS-managed communication endpoint locally or across networks. **TCP** provides an ordered, retransmitted, flow-controlled byte stream while **dropping app message boundaries**; **UDP** delivers discrete datagrams with different guarantees; **Unix domain sockets** enable local IPC without IP overhead. For two programs to collaborate cleanly, they must share **addressing, transport, framing, encoding, message semantics, and error contracts**.

Writing reliable socket software goes far beyond `connect` and `send`. Robust systems **read complete frames, enforce bounds, handle EOF and partial I/O, apply deadlines and backpressure**, and never confuse transport delivery with committed work. When side effects matter, **sent** never equals **committed**—durable state and idempotency bridge the gap.

From sockets, networking connects straight back to core computer science: **binary encoding, streaming parsers, queue data structures, OS process/memory isolation, concurrency, program correctness, database transactions, and distributed systems**. Distinguishing **endpoint, connection, byte stream, framed message, and committed outcome** equips you to build networked programs that are **correct, secure, and resilient under real-world failures**.
