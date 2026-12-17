# Zero-Copy, sendfile, and Scope of Benefits

## Lesson Objectives

After this lesson, you will be able to:

- Explain the overhead of traditional file transfer paths through user space.
- Describe zero-copy at the operating system level and distinguish it from the idea that "no bytes are ever copied."
- Use `sendfile()` on Linux to transfer data from a file to a TCP socket.
- Use `FileChannel.transferTo()` in Java and handle partial transfers.
- Identify the roles of the page cache, socket buffer, kernel, and NIC in the data path.
- Determine when TLS, compression, data transformation, or platform constraints reduce the benefit of `sendfile`.
- Measure effectiveness using throughput, CPU, system calls, memory bandwidth, and latency rather than relying solely on API names.

## 1. Cost of the Traditional File Transfer Path

Suppose a server reads a file from disk and sends its contents over TCP. With the traditional approach, the application calls `read()` to copy data from the kernel into a user-space buffer, then calls `write()`/`send()` to copy data back into the kernel via the socket.

Conceptual path:

1. Storage loads data into the kernel's page cache if it is not already cached.
2. `read()` copies data from the page cache/kernel buffer into the application's buffer.
3. `write()`/`send()` copies data from the user buffer into the kernel's socket buffer.
4. TCP handles sequence numbers, congestion control, and segmenting the data.
5. The network stack passes packets down to the driver and NIC for transmission onto the network.

~~~mermaid
flowchart TD
    A[File on storage] --> B[Kernel page cache]
    B -->|read: copy| C[User-space buffer]
    C -->|write/send: copy| D[Kernel socket buffer]
    D --> E[TCP/IP stack]
    E --> F[NIC / network]
~~~

For large files or high connection counts, routing data through user space can consume CPU, memory bandwidth, and system call time. The application may not need to inspect or modify every byte; it simply wants to transfer the exact file contents to the socket.

**Zero-copy APIs** help eliminate certain data copies between kernel and user space and can also reduce context switches or system calls. However, "zero-copy" names a family of data-path optimizations; it should not be taken literally as meaning zero copies, memory mappings, DMA transfers, or packet processing occur anywhere.

## 2. What Does Zero-Copy Actually Mean?

In the context of sending files over sockets, the goal is usually to avoid passing the entire payload through an application-managed buffer. The kernel can reference pages in the page cache, attach them to appropriate buffers/sockets, and let the network stack and NIC handle transmission.

~~~mermaid
flowchart TD
    A[File data] --> B[Kernel page cache]
    B --> C[sendfile / kernel-assisted transfer]
    C --> D[TCP socket / network stack]
    D --> E[NIC / network]
    C -.->|No payload copy through user buffer| F[Application only specifies offset and length]
~~~

Potential benefits:

- Fewer payload copies between kernel and user space.
- Less CPU cache pollution caused by large copies.
- Less repetitive read/write work in the application.
- Fewer system calls when an API transfers large chunks in one call.
- Frees CPU for other logic when the server serves many files.

Operations that still occur:

- Storage may still have to read data into the page cache.
- The kernel still manages socket buffers, TCP state, checksums, congestion control, and packet scheduling.
- The NIC may use DMA to read data from memory, though drivers/hardware may still require mapping, descriptors, or copies depending on the platform.
- Headers, metadata, and certain data portions may still be copied.
- TLS, compression, user-space encryption, or content processing may require bringing data through user space.

Therefore, think of zero-copy as **eliminating unnecessary copies along the data path**, not an absolute guarantee of zero copying from storage to wire.

## 3. `sendfile()` on Linux

`sendfile()` is a system call that transfers data between two file descriptors without requiring the application to read payload into a user-space buffer. The common use case is transferring data from a source file descriptor to a destination TCP socket.

Linux prototype:

~~~c
#include <sys/sendfile.h>

ssize_t sendfile(int out_fd, int in_fd, off_t *offset, size_t count);
~~~

Parameters:

- `out_fd`: destination file descriptor, typically a TCP socket.
- `in_fd`: source file descriptor, typically a file opened for reading.
- `offset`: starting position in the file. If `NULL`, the current file offset of `in_fd` is updated. If a valid pointer is given, the kernel uses that value as the offset and updates the pointed-to value; the shared file offset of `in_fd` is not modified this way.
- `count`: maximum bytes to transfer in this call.

The return value is the number of bytes actually transferred. A single call may transfer fewer than `count` bytes; the application must advance the offset and loop until all bytes are sent or EOF/error occurs.

### C Example: Sending a File Over a TCP Socket

~~~c
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <sys/sendfile.h>
#include <sys/stat.h>
#include <unistd.h>

int send_file(int client_fd, const char *path) {
    int file_fd = open(path, O_RDONLY);
    if (file_fd < 0) return -1;

    struct stat st;
    if (fstat(file_fd, &st) < 0) {
        close(file_fd);
        return -1;
    }

    off_t offset = 0;
    off_t remaining = st.st_size;

    while (remaining > 0) {
        size_t chunk = remaining > 1024 * 1024
            ? 1024 * 1024
            : (size_t)remaining;

        ssize_t sent = sendfile(client_fd, file_fd, &offset, chunk);

        if (sent > 0) {
            remaining -= sent;
            continue;
        }
        if (sent == 0) {
            // EOF before sending the full observed size.
            break;
        }
        if (errno == EINTR) {
            continue; // Interrupted by signal; retry.
        }
        close(file_fd);
        return -1;
    }

    close(file_fd);
    return remaining == 0 ? 0 : -1;
}
~~~

This example assumes a blocking socket and illustrates a synchronous transfer; if `sendfile()` errors out, the function stops and returns an error. It is not a complete HTTP server. For non-blocking sockets, do not use this function as-is: keep `file_fd`, `offset`, and `remaining` in connection state, wait for `poll()`/`epoll` or the event loop to signal writable, and resume. Production code must also handle timeouts, peer disconnects, and `SIGPIPE` per application policy. If the file can change while sending, define semantics for file size/version instead of assuming initial metadata remains valid.

On Linux, a single `sendfile()` call is capped at a kernel-imposed maximum byte count (currently documented as `0x7ffff000` bytes). Splitting transfers into moderate chunks makes partial transfer handling, cancellation, and fairness easier. The example uses 1 MiB chunks to illustrate looping, not as a mandatory optimal size.

### What `sendfile()` Does Not Do

- Does not generate HTTP headers, content length, or application framing.
- Does not manage business retries or guarantee the client saved the file.
- Does not bypass TCP congestion control, receive windows, or retransmissions.
- Does not guarantee a single call transfers all requested bytes.
- Does not work identically across every pair of file descriptors or every OS.

## 4. Sending Headers Before File Contents

An HTTP server usually has to send the status line and headers before the body. The application can use `send()` for the small header portion, then `sendfile()` for the file body. Both parts must be sent in strict order on the same connection.

Example sequence:

~~~text
1. Build response header (status, Content-Length, Content-Type...)
2. Send full header over socket, handling partial writes if any
3. Call sendfile() with file offset and body byte count to send
4. Loop until full body, EOF, or error
5. Close/keep connection per HTTP framing and lifecycle
~~~

Never call `sendfile()` for the body while header bytes are still pending in a write queue; if two threads send concurrently without ordering, the client can receive body bytes before headers or interleaved data. In event-driven servers, headers and file bodies must share a single ordered output queue or be coordinated by a single state machine.

## 5. `FileChannel.transferTo()` in Java

Java NIO provides `FileChannel.transferTo(position, count, target)` to transfer bytes from a file channel to a `WritableByteChannel`. When the target is a socket channel, the JVM can leverage OS optimizations such as `sendfile` when platform and conditions allow.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class FileSender {
    public static void transfer(Path path, SocketChannel client)
            throws IOException {
        try (FileChannel file = FileChannel.open(path, StandardOpenOption.READ)) {
            long position = 0;
            long size = file.size();

            while (position < size) {
                long sent = file.transferTo(position, size - position, client);

                if (sent > 0) {
                    position += sent;
                    continue;
                }

                // transferTo can return 0 when target cannot accept more temporarily,
                // or when no data remains. For non-blocking sockets, wait for
                // OP_WRITE then retry; avoid busy-loops.
                waitUntilWritable(client);
            }
        }
    }

    private static void waitUntilWritable(SocketChannel client)
            throws IOException {
        // Placeholder: integrate your server's Selector/deadline here.
        // Do not use Thread.yield() or a busy-loop as a production wait mechanism.
        throw new UnsupportedOperationException("Implement selector wait");
    }
}
~~~

This is an illustrative skeleton showing how to track `position`; `waitUntilWritable()` is a placeholder that must be implemented for your application's I/O model. Even with blocking sockets, `transferTo()` can return fewer bytes than requested, so the loop advancing `position` remains necessary. With non-blocking sockets, register/wait for `OP_WRITE` instead of spinning when no progress is made.

`transferTo()` does not guarantee the JVM always uses zero-copy. Whether the optimization engages depends on OS, filesystem, channel type, TLS, kernel limits, and JDK version. The API expresses intent to transfer data between channels; the runtime picks an available mechanism.

## 6. `sendfile()`, `mmap()`, and Copying Through User Space

There are multiple ways to build a file-serving server:

| Approach | Conceptual Data Path | Characteristics |
|---|---|---|
| `read()` + `write()` | Page cache → user buffer → socket buffer | Easy to transform data, though payload passes through user space with extra copies. |
| `mmap()` + `write()` | File mapped into address space; `write()` sends memory over socket | Avoids an explicit `read()` copy, yet `write` usually still moves data into the kernel socket path. |
| `sendfile()` | File/page cache → kernel-assisted socket transfer | Can avoid copying payload through user buffers and lower syscall overhead. |
| `splice()` | Transfers data between file descriptors via a kernel pipe | Enables kernel-to-kernel pipelines; requires a pipe and backpressure management. |
| `FileChannel.transferTo()` | Java API requesting channel-to-channel transfer | May map to `sendfile` or equivalent fast path; not guaranteed on all platforms. |

`mmap()` is not automatically zero-copy when sending over a socket. If an application reads mapped memory and calls `write()`, the kernel may still copy payload into socket buffers. Conversely, `sendfile()` can cut copies but prevents the application from easily modifying bytes before sending.

`splice()` on Linux moves data between file descriptors via a pipe without pulling payload into user-space buffers in the usual way. It is a lower-level API requiring understanding of pipe capacity, partial transfers, and readiness. Do not pick it solely by name; measure its benefit on real workloads.

## 7. When Do Zero-Copy / sendfile Shine?

Benefits are typically clearer when:

- The server sends static files or pre-built content without needing byte-by-byte transformation.
- Payloads are large or concurrent file-transfer connections are high.
- CPU or memory bandwidth is bottlenecked on data copying.
- Data can be served from the page cache or sufficiently fast storage.
- The server can transfer files directly to sockets and handle partial transfers cleanly.

Suitable examples:

- Web servers serving static assets, packages, images, or pre-encoded video.
- File download services sending immutable content by offset.
- Internal proxies forwarding files or objects without inspecting payloads in user space.
- Backup/distribution services transferring large blobs over TCP.

Benefits may be small when:

- Payloads are small and network overhead or latency dominates total time.
- The server is bottlenecked on disk I/O, network, TLS encryption, compression, or application logic rather than memory copies.
- Data must be edited, filtered, compressed, or encrypted in user space before sending.
- Files are not in the page cache and storage is slow.
- The runtime or OS does not support a fast path for the channel types used.

Zero-copy does not increase link bandwidth and does not reduce RTT. It optimizes the data path inside the host. If the bottleneck is a router, WAN, congestion window, receiver, or disk, reducing host copies may not improve end-to-end throughput.

## 8. TLS, Compression, and Cases That Alter the Fast Path

### TLS

With user-space TLS termination, the application typically takes plaintext, encrypts it into TLS records, and sends ciphertext. This requires processing data in user space and can prevent the simple `sendfile()` path.

Some platforms support **kTLS (kernel TLS)** to offload part of TLS record processing into the kernel, allowing combination with certain optimized file transfer paths. However, support depends on kernel, cipher suite, TLS configuration, NIC, and library/runtime. Never assume `sendfile()` over a TLS socket is always zero-copy.

### Compression or Content Transformation

If the server must compress files, add watermarks, filter bytes, substitute content, or generate per-user payloads, data must be processed before or during sending. A pipeline may use application buffers, workers, or different APIs; `sendfile` benefits may shrink because the payload is no longer raw file bytes.

### Range Requests and Offsets

`sendfile()` supports sending a file region via offset and count. This fits HTTP range requests or download resumption, though the application must validate ranges, check for overflow, ensure offsets stay within file bounds, and handle cases where the file changes between sizing and sending.

## 9. Backpressure and Partial Transfers

A fast path does not eliminate backpressure. A socket may stop accepting data because its send buffer is full, the receiver advertises a small receive window, or congestion control limits in-flight data. Both `sendfile()` and `transferTo()` can return fewer bytes than requested.

A sender must maintain:

- An open file descriptor/channel for the duration of the transfer.
- Current offset and remaining byte count.
- Wait state for socket writability.
- Deadlines, cancellation, and retry policies when a client disconnects.
- Ordering between headers, file body, and subsequent application data.

~~~mermaid
flowchart TD
    A[Current offset and remaining bytes] --> B[Call sendfile / transferTo]
    B --> C{Bytes returned}
    C -->|Greater than 0| D[Update offset and remaining]
    D --> E{More data?}
    E -->|Yes| B
    E -->|No| F[Transfer complete]
    C -->|0 or temporarily stalled| G[Check EOF / wait writable / deadline]
    G --> B
    C -->|Error| H[Handle disconnect or I/O error]
~~~

For non-blocking sockets, `EAGAIN`/`EWOULDBLOCK` or a 0 result must be handled via readiness events. Do not loop tightly, as that creates a busy-loop and burns CPU. If the peer closes the connection, stop the transfer and release the file descriptor.

## 10. Safety When Serving Files

Zero-copy only optimizes the transfer path; it does not make file serving automatically secure. The server must still:

- Map URLs/paths to files inside allowed directories; never concatenate paths from unvalidated input.
- Prevent path traversal and enforce access permissions.
- Determine appropriate content size and media type.
- Prevent clients from requesting out-of-bounds offsets/counts or causing integer overflow.
- Limit concurrent transfers, transfer rates, and file descriptor hold times.
- Handle files replaced, truncated, or modified mid-transfer according to defined semantics.
- Never assume a TCP ACK means the client saved the file successfully; use application-level confirmation if business logic requires it.

When serving sensitive files, TLS and access control remain essential. Zero-copy provides neither encryption, authentication, nor authorization.

## 11. Measure Effectiveness Rather Than Trusting API Names

To tell whether `sendfile` truly helps a workload, compare the same server under identical conditions:

1. Use the same files, sizes, clients, connection counts, and bandwidth limits.
2. Measure a `read()` + `write()` baseline against the `sendfile()`/`transferTo()` version.
3. Measure throughput, completion time, user/system CPU, context switches, and memory bandwidth if available.
4. Monitor disk reads, page cache hits, socket queues, retransmissions, and network utilization.
5. Test both small and large files, hot and cold caches, single and multiple connections.
6. Test TLS/compression if production uses them.
7. Repeat measurements and report latency percentiles, not just averages.

Useful Linux commands:

~~~bash
time curl -o /dev/null http://127.0.0.1:8080/large-file.bin
pidstat -p <PID> 1
perf stat -p <PID> -e task-clock,context-switches,cpu-migrations,page-faults
ss -tinm
~~~

Replace `<PID>` with the server's process ID and the URL with your test endpoint. Available `perf` events depend on CPU/kernel and permissions; not every machine supports the same counters. Measuring over loopback helps isolate CPU/memory paths, though it does not represent a physical NIC or WAN.

Wireshark or packet captures help inspect throughput, segment size, retransmissions, RTT, and transfer duration. A capture alone cannot prove the kernel used zero-copy; combine it with CPU/syscall metrics, tracing, or runtime/platform documentation.

## 12. Diagnosing Why sendfile Is Not Faster

If enabling `sendfile` does not raise throughput or lower CPU, check in order:

1. **Locate the bottleneck:** CPU copy, disk, network, TLS, compression, or receiver.
2. **Verify the fast path:** does the runtime/kernel support a fast path for that combination of file descriptor and socket?
3. **Check partial transfers:** is the app advancing offsets properly, waiting for writability, and avoiding busy-loops?
4. **Check caching:** is the file in the page cache, or is every request waiting on storage?
5. **Check TLS:** is encryption running in user space, or is kTLS supported and active?
6. **Check file size:** tiny payloads may incur setup and metadata costs outweighing copy savings.
7. **Check the network:** are congestion, receive windows, retransmissions, or bandwidth caps limiting speed?
8. **Compare user/system CPU:** user-space copies may drop while kernel processing or TLS still consumes CPU.

## 13. Common Misconceptions

- **"Zero-copy means zero copies happen anywhere."** It generally cuts copies between kernel and user space; page cache, socket path, drivers, and NICs may still move data.
- **"`sendfile()` sends directly from disk to the NIC."** Data typically moves through the page cache/kernel networking path; storage and NICs may use DMA, not a single trivial physical bypass.
- **"One `sendfile()` call sends the full `count`."** The API can return partial transfers; update offset and loop.
- **"`mmap()` then `write()` is definitely zero-copy."** Writing to a socket may still copy data into kernel socket buffers.
- **"Java `transferTo()` always uses `sendfile`."** The JVM uses fast paths only when platform and conditions allow; there is no guarantee across every runtime/channel.
- **"TLS has no effect on zero-copy."** User-space TLS usually processes plaintext/ciphertext and breaks the fast path; kTLS supports certain specific cases.
- **"Zero-copy makes TCP faster in all scenarios."** It does not fix bottlenecks in the network, disk, congestion control, receiver, or application logic.
- **"TCP ACK means the file is saved on the client."** ACKs only confirm transport receipt; the application needs separate confirmation to know the file was written to disk.

## Key Takeaways

Transferring files via `read()` then `write()` normally routes payloads through user-space buffers and can add extra copies and syscall overhead. `sendfile()` on Linux and `FileChannel.transferTo()` in Java let the kernel/runtime move data from files to sockets while potentially avoiding user-space payload copies. Zero-copy is a data-path optimization, not a guarantee of zero copying or processing. Both APIs can perform partial transfers, requiring management of offsets, remaining bytes, readiness, and backpressure. User-space TLS, compression, or content transforms can reduce benefits; kTLS and fast paths are platform-dependent. Conclude effectiveness only after measuring throughput, CPU, system calls, cache, disk, and network under production-like workloads.
