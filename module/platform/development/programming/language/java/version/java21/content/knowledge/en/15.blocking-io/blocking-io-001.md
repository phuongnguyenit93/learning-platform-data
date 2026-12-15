# How virtual threads work with sockets and waiting operations

Virtual threads enable Java code to keep using familiar blocking APIs such as Socket.read(), ServerSocket.accept(), or BlockingQueue.take() without necessarily holding a platform thread for the entire wait duration. When a blocking operation supported by the JDK can unmount a virtual thread, the JVM pauses that virtual thread and releases the carrier to run other tasks.

When the operation can continue, the virtual thread is placed back onto the scheduler and resumes execution, potentially on a different carrier. This mechanism allows applications to handle many concurrent connections using a thread-per-connection or thread-per-request model without creating an OS thread for every connection.

Virtual threads do not make data travel faster across the network and do not shorten remote server response times. Their main benefit is application scalability and throughput when many tasks are waiting concurrently.

## 1. How do virtual threads wait on sockets?

A virtual thread is not permanently bound to a platform thread. When running, it is mounted onto a carrier thread. If the virtual thread calls a blocking socket API and there is not yet data or a result to continue, the JDK can pause the virtual thread and unmount it from its carrier.

The process can be visualized as follows:

~~~text
Virtual thread calls Socket.read()
             |
             v
       No data yet?
             |
             v
   Virtual thread is parked
   and unmounted from carrier
             |
             v
   Carrier runs another virtual thread
             |
             v
      Socket readable?
             |
             v
   Scheduler puts virtual thread
   back into the execution queue
             |
             v
   Virtual thread mounts on carrier
   and resumes from the waiting point
~~~

The application still sees a synchronous call: read() returns only when data arrives, EOF is reached, or an error occurs. Registering for I/O readiness, unmounting, and rescheduling are managed by the JDK/JVM. There is no need to write callbacks or polling loops manually just to yield the CPU.

The carrier is released while the virtual thread waits, while the socket connection and task state are preserved. Once data is ready, the virtual thread continues executing the code after the blocking call.

## 2. Supported socket operations

In Java 21, the networking APIs in java.net and java.nio.channels have been updated to work with virtual threads. Typical blocking operations include:

| API | Operation that can wait | Example |
|---|---|---|
| Socket | Connecting, reading, and writing TCP data | connect(), InputStream.read(), OutputStream.write() |
| ServerSocket | Waiting for incoming connections | accept() |
| DatagramSocket | Waiting for UDP datagrams | receive() |
| SocketChannel | Connecting, reading, and writing in blocking mode | connect(), read(), write() |
| ServerSocketChannel | Waiting for connections in blocking mode | accept() |
| DatagramChannel | Receiving and sending datagrams in blocking mode | receive(), send() |

When these operations are called from a virtual thread, the JDK can unmount the virtual thread while waiting for I/O. With channels in non-blocking mode, programs typically use a selector or an event-driven mechanism; that is a different model and is not a prerequisite for using virtual threads.

There is no need to rewrite all socket code to non-blocking style just because an application uses virtual threads. For many server applications, blocking APIs combined with one virtual thread per connection or request keep the code simpler and easier to follow.

## 3. Example: reading from a socket in a virtual thread

The example below connects to a TCP service, sends a line of data, and waits for a response line. Both connect() and readLine() can block; because the task runs in a virtual thread, the carrier can be used for other tasks while waiting on the socket:

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualSocketClient {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> result = executor.submit(() -> {
                try (Socket socket = new Socket()) {
                    socket.connect(
                            new InetSocketAddress("service.example", 9000),
                            3_000
                    );
                    socket.setSoTimeout(5_000);

                    var reader = new BufferedReader(
                            new InputStreamReader(
                                    socket.getInputStream(),
                                    StandardCharsets.UTF_8
                            )
                    );
                    var writer = new BufferedWriter(
                            new OutputStreamWriter(
                                    socket.getOutputStream(),
                                    StandardCharsets.UTF_8
                            )
                    );

                    writer.write("PING");
                    writer.newLine();
                    writer.flush();

                    return reader.readLine();
                }
            });

            System.out.println(result.get());
        }
    }
}
~~~

The address service.example:9000 represents a real TCP service in a deployment environment. This example illustrates the following points:

- connect() can wait for connection establishment; the timeout bounds the wait duration.
- readLine() waits for incoming data or EOF; while waiting, the virtual thread can unmount.
- setSoTimeout() sets a limit for socket read operations; the virtual thread can still yield the carrier during the wait.
- try-with-resources closes the socket when the task finishes, even if an error occurs.
- If Future.get() is called from a virtual thread, waiting for the result can also park the virtual thread and release the carrier.

In production code, it is necessary to handle timeouts, connection errors, protocol framing, payload size limits, and closing the socket when a request is canceled.

## 4. Example: a server accepting multiple connections

Servers often need to wait for incoming connections and handle multiple clients concurrently. ServerSocket.accept() is a blocking call. Each accepted socket can be handed off to a virtual thread for processing:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class VirtualSocketServer {
    static void handle(Socket socket) {
        try (socket) {
            var reader = new BufferedReader(
                     new InputStreamReader(
                             socket.getInputStream(),
                             StandardCharsets.UTF_8
                     ));
            var writer = new PrintWriter(
                     socket.getOutputStream(),
                     true,
                     StandardCharsets.UTF_8
             );

            String message = reader.readLine();
            if (message != null) {
                writer.println("Received: " + message);
            }
        } catch (IOException e) {
            // Log or handle the error for this connection.
        }
    }

    public static void main(String[] args) throws IOException {
        try (var server = new ServerSocket(8080);
             ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            while (!server.isClosed()) {
                Socket client = server.accept();
                executor.submit(() -> handle(client));
            }
        }
    }
}
~~~

In this example, the accept() loop runs on the main thread, while each handle() call runs in a virtual thread created by the executor. If the accept loop itself is run inside a virtual thread, the accept() call can unmount that virtual thread while waiting for incoming connections.

Each handler can read from or write to the socket synchronously. When a client has not sent data yet, the corresponding handler waits without necessarily occupying a carrier. Other handlers can still run on the released carrier.

This example focuses on the connection-handling model. A real-world server needs a shutdown procedure to close the ServerSocket, terminate the accept loop, wait for handlers, and apply appropriate ingress load limits.

## 5. Other waiting operations can also yield the carrier

The benefits of virtual threads are not limited to sockets. Many waiting APIs in the JDK use the park mechanism to suspend virtual threads. Common examples include:

| API | Waiting scenario |
|---|---|
| Thread.sleep() | Waiting for a duration to elapse |
| LockSupport.park() | Waiting to be unparked or woken up by an event |
| BlockingQueue.take() | Waiting for an element to appear in the queue |
| Semaphore.acquire() | Waiting for a permit |
| CountDownLatch.await() | Waiting for the counter to reach 0 |
| Future.get() | Waiting for a task to complete |
| ReentrantLock.lock() | Waiting to acquire a lock |

For example, a virtual thread can wait for a message from a queue:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

BlockingQueue<String> queue = new LinkedBlockingQueue<>();

Thread worker = Thread.ofVirtual().start(() -> {
    try {
        String message = queue.take();
        process(message);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

queue.put("new message");
~~~

When the queue is empty, take() waits until an element becomes available. The virtual thread can park and yield the carrier; when an element is added, the task is woken up and continues. There is no need to dedicate a platform thread just to sit waiting on the queue.

These APIs do not replace synchronization rules or resource management. For example, a Semaphore can limit how many tasks access a service concurrently, while a BlockingQueue facilitates data exchange between producers and consumers.

## 6. Not every blocking operation unmounts

Do not assume that calling any blocking API will necessarily release the carrier from a virtual thread. In Java 21, there are blocking cases that still hold the carrier:

- Many filesystem or file I/O operations depend on OS limitations and JDK implementation details; the virtual thread may remain mounted while waiting.
- Object.wait() is a case with an implementation limitation in Java 21; the operation can hold the carrier even though the monitor is released while waiting.
- If a virtual thread blocks while inside a synchronized block or method, it becomes pinned to its carrier.
- When a virtual thread executes a native method or foreign function, it cannot unmount for the duration of that call.

It is important to distinguish between two phenomena:

| Phenomenon | What happens | Impact |
|---|---|---|
| Blocking with unmount | The virtual thread is parked and the carrier is released | The carrier can run other virtual threads |
| Blocking without unmount due to implementation limits | The virtual thread remains mounted and the carrier is held | The scheduler may need to compensate by adding carriers in some cases |
| Pinning | The virtual thread cannot unmount because it is in a synchronized region or native/foreign call | The carrier is held; the scheduler does not compensate for pinning by expanding parallelism |

JEP 444 describes that the scheduler may temporarily expand parallelism to compensate for certain blocking operations that cannot unmount due to OS or JDK limitations, such as many filesystem operations and Object.wait(). This compensation mechanism does not apply to pinning. Therefore, do not conflate every case where a carrier is held with pinning.

The monitor pinning behavior described here applies to the Java 21 runtime. Starting in JDK 24, JEP 491 changes the mechanism so that virtual threads can unmount when blocking inside a synchronized block or method. When running on a newer JDK, evaluate behavior according to that runtime; do not apply Java 21-specific warnings as a universal rule across all versions.

## 7. Notes on java.io streams over sockets in Java 21

Applications commonly use BufferedInputStream, BufferedOutputStream, BufferedReader, BufferedWriter, PrintStream, or PrintWriter to work with socket streams.

In Java 21, these JDK classes were adjusted to avoid unnecessary pinning when used directly: they use explicit locks instead of intrinsic monitors in the relevant code paths. When these classes are subclassed, the previous synchronization behavior is preserved.

This does not mean that all custom code using synchronized around streams is safe for unmounting. If an application holds its own monitor while performing blocking socket reads or writes, the virtual thread can still be pinned under Java 21 rules.

Do not share the same InputStream, OutputStream, Reader, or Writer across multiple concurrent tasks unless the protocol clearly defines synchronization. These streams do not inherently guarantee that arbitrary combinations of concurrent reads and writes are safe.

## 8. Interrupts and timeouts when waiting on sockets

Java 21 updated the blocking I/O methods of Socket, ServerSocket, and DatagramSocket so they are interruptible when called from a virtual thread.

If a virtual thread blocked in an I/O operation on these socket types is interrupted, the thread is woken up and the socket is closed. Because the socket is closed, applications should not treat interruption as a way to pause a single read and then continue using the same connection as if nothing happened.

Example:

~~~java
Thread reader = Thread.ofVirtual().start(() -> {
    try (Socket socket = new Socket("service.example", 9000)) {
        int data = socket.getInputStream().read();
        System.out.println(data);
    } catch (IOException e) {
        // Handle the I/O error or the socket being closed on interrupt.
    }
});

// In another control thread:
reader.interrupt();
~~~

With these socket APIs, interrupting can close the socket and cause the waiting operation to fail with an I/O error. For SocketChannel and channels implementing InterruptibleChannel, interruptible behavior already existed previously; interruption during blocking I/O closes the channel according to the channel contract.

Timeouts and interrupts address two different needs:

- **Timeout** bounds how long to wait for an operation, such as Socket.connect(address, timeout) or Socket.setSoTimeout(timeout) for read operations.
- **Interrupt** signals a task that it should stop; for blocking sockets in Java 21 virtual threads, this also closes the socket.

Applications should define explicit policies for both timeouts and task cancellation. Virtual threads make waiting cheaper in terms of platform threads, but connections or requests should not be allowed to wait indefinitely.

## 9. Backpressure and resource limits

Virtual threads help manage a large number of waiting tasks, but they do not give target services infinite processing capacity. If thousands of virtual threads simultaneously wait for connections or send requests to a database, the system can still exhaust connections, memory, sockets, or quotas.

Some practical guidelines:

- Use one virtual thread per task or connection when the blocking model fits; do not pool virtual threads to reuse them.
- Constrain scarce resources using connection pools, Semaphores, rate limiters, or request concurrency limits.
- Set connect timeouts, read timeouts, and request-level deadlines.
- Close sockets and response streams upon completion or task cancellation.
- Measure concurrent connections, waiting tasks, I/O wait times, timeout errors, and memory usage under representative load.

Do not use an unbounded virtual thread executor as a backpressure mechanism. If incoming load can grow faster than processing capacity, implement admission control or bounded queues at the application layer.

## 10. How to observe runtime behavior

When inspecting a socket processing path, you can monitor:

1. Number of running virtual threads and waiting virtual threads.
2. Number of active carrier threads.
3. Wait times for connect, accept, read, and write.
4. Open socket counts, connection pools, and timeout rates.
5. Pinning events if there are synchronized blocks or native calls around blocking operations.

Java Flight Recorder includes the jdk.VirtualThreadPinned event to help detect virtual threads pinned for extended durations. On Java 21, tracing can be enabled during investigation:

~~~shell
java -Djdk.tracePinnedThreads=full -jar application.jar
~~~

Enable tracing only when diagnosing issues because output can be verbose. A file I/O operation or Object.wait() holding a carrier does not automatically mean pinning; inspect the stack trace and blocking context to determine the root cause.

## 11. Applicability criteria

| Question | Evaluation guideline |
|---|---|
| Does the task wait on socket connect, accept, read, or write? | Virtual threads are usually a good fit because JDK 21 supports unmounting for blocking network I/O |
| Does the task wait on a queue, semaphore, latch, or future? | These waiting APIs typically park the virtual thread and release the carrier |
| Is the task primarily running continuous CPU work? | Virtual threads do not increase CPU capacity; bound parallelism to CPU resources |
| Does the task perform file I/O or Object.wait()? | Verify specific behavior because Java 21 has cases that hold the carrier, though the scheduler may compensate |
| Does the task block inside synchronized or a native call? | Check for pinning because the carrier is held and the scheduler does not compensate for pinning |
| Do many virtual threads call a service with a quota? | Add concurrency limits and backpressure |
| Do you need to cancel a waiting socket operation? | Consider interrupting or closing the socket; understand that interrupting may close the socket |

Virtual threads fit sockets and many waiting operations well because applications can keep readable blocking code while carriers are reused. To achieve scalability, it is essential to understand exactly which operations unmount, which hold carriers, how interrupts affect sockets, and what the system's resource limits are.

## References

- [Oracle Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [Oracle Java SE 21 API — Socket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Socket.html)
- [Oracle Java SE 21 API — ServerSocket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/ServerSocket.html)
- [Oracle Java SE 21 API — DatagramSocket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/DatagramSocket.html)
