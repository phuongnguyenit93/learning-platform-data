# Large messages and streaming body handling in ActiveMQ Artemis

> **Chapter:** Artemis Storage  
> **Focus:** How Artemis manages **large messages**, how bodies are streamed and written to disk, which APIs Java applications must use to avoid holding an entire file in heap, and how to verify integrity, transactions, ACKs, and disk resources. Core API examples use the `artemis-core-client` client; the JMS section clearly explains the limits of `BytesMessage`/`TextMessage`. Do not apply verbatim to ActiveMQ Classic.

## 1. Problem: a 2 GiB file should not become a 2 GiB Java object

A service receives medical images or report files and sends their contents to queue `files.in` for a worker to archive and verify checksums. Suppose the file is 2 GiB while both producer and consumer JVMs only have a 512 MiB heap.

The dangerous approach:

~~~java
// WRONG example for large files: reading the entire body into one byte[].
byte[] entireFile = java.nio.file.Files.readAllBytes(inputPath);
javax.jms.BytesMessage m = session.createBytesMessage();
m.writeBytes(entireFile);
producer.send(m);
~~~

That snippet can hit `OutOfMemoryError` before the JMS provider even begins transmitting data. If the producer builds a giant `String` and calls `TextMessage.setText(text)`, the same problem occurs on the application side.

Artemis supports **large messages** to avoid forcing brokers/clients to keep the entire body in heap. Still, distinguish carefully:

1. **Broker large-message storage:** the body is broken into chunks and persisted as large-message data instead of residing whole inside regular message buffers.
2. **How Java creates/reads the body:** application code must use streaming APIs to avoid constructing a `byte[]` or `String` holding the full body prior to sending.
3. **Durability and transactions:** streaming successfully does not equal a committed send transaction, and the file written by a consumer does not participate in the same transaction as the JMS ACK.

**Goal:** send/receive large files with application memory roughly proportional to buffer size rather than total file size, while still verifying checksums and handling redeliveries safely.

## 2. What is an Artemis large message?

Conceptually, Artemis separates regular messages from **large messages** based on client/protocol mechanisms and a configurable size threshold. With the **Artemis Core client**, the `minLargeMessageSize` option determines the threshold at which the client sends a message using the large-message mechanism; the common default in Artemis Core is **100 KiB (102,400 bytes)**, though you must check your actual version/client/protocol.

When sending via streaming:

~~~mermaid
flowchart LR
    F["Source file"] --> I["InputStream"]
    I --> C["Artemis Core client: sends body chunks"]
    C --> N["Network / broker acceptor"]
    N --> L[("Large-message body files")]
    N --> J[("Journal: metadata / references")]
    J --> Q["Queue reference"]
    Q --> O["Consumer OutputStream"]
    L --> O
    O --> D["Destination file"]
~~~

Logical model:

- **Metadata/routing/queue references** are managed by the broker through the journal, bindings, and related structures.
- **Large content (the body)** is managed by Artemis outside the regular small-message body path, using the broker's large-messages directory.
- Sending/receiving the body can happen chunk by chunk; neither producer nor consumer is forced to hold the full body in RAM.
- One body may still be referenced by multiple queues/subscriptions. File cleanup depends on the lifecycle of **all references**, not just one consumer ACKing.

**Do not assume every message always creates exactly one file with a predictable name.** File layout, chunking, reference counting, and cleanup timing are internal details that can vary across versions.

### 2.1. Large messages and paging are not the same thing

| Aspect | Large message | Paging |
|---|---|---|
| Primary issue | **One message with a large body** | **Total data volume of an address/backlog** exceeds memory management threshold |
| Typical trigger | Message/stream size exceeds client/protocol threshold | Address fills up per `max-size-bytes` and `address-full-policy=PAGE` |
| Scope | Body of a large message | Backlog state of an address |
| Where stored | Body data managed by large-message subsystem | Paging store/page files per address |
| Independent or related? | Large messages can still contribute to backlog/paging pressure | Paging can occur even when every individual message is small |

**Do not tune `max-size-bytes` thinking you changed `minLargeMessageSize`.** Those two numbers solve two different problems.

### 2.2. A large message is not a third routing type

A large message is still sent to an **address**, routed to queues via **anycast/multicast**, and carries headers, properties, delivery mode, TTL, and transactions like any other message. The large-message mechanism does not create separate queues, change selectors, or alter send/receive permissions.

If a multicast address has multiple durable queues, the broker must retain the body while unfinished references exist. Never assume a large-message file is deleted immediately once one consumer ACKs.

## 3. Which memory allocations actually matter?

When sending/receiving an `N`-byte file, application memory can come from:

~~~text
N: file/body size
B: byte[] size of the read/write loop (e.g., 64 KiB)
P: number of concurrent messages in flight
K: client transport buffers, protocol buffers, metadata, compression state...

Good streaming model:
  application holds O(P × B + K), not O(P × N).

readAllBytes()/setText(giantString) model:
  application may hold O(P × N), plus extra copies during encoding/copying.
~~~

This is an **asymptotic memory complexity model**, not an exact heap sizing formula; Artemis and JVM buffers also consume memory. What matters is never allocating a single Java object holding the entire body.

### 3.1. Do not confuse `readBytes(chunk)` with end-to-end streaming

A consumer can read a `BytesMessage` in chunks:

~~~java
byte[] buffer = new byte[64 * 1024];
int n;
while ((n = bytesMessage.readBytes(buffer)) != -1) {
    output.write(buffer, 0, n);
}
~~~

This avoids allocating one massive `byte[]` inside the **application read loop**, but **does not by itself prove** the provider streamed from network/disk without materializing the body on the client beforehand. Similarly, repeated `BytesMessage.writeBytes(buffer, 0, n)` calls may still build the message body inside a client-side buffer.

For streaming across **the entire send/receive path** with Artemis Core, use `ClientMessage.setBodyInputStream(InputStream)` and `ClientMessage.saveToOutputStream(OutputStream)` as shown in the hands-on section.

### 3.2. `TextMessage` can trigger large-message storage while Java still holds the `String`

If the app calls:

~~~java
String hugeText = loadHugeTextIntoMemory();
TextMessage m = session.createTextMessage(hugeText);
producer.send(m);
~~~

Artemis may handle the large body at the transport/store layer, **yet `hugeText` is already sitting in the producer's heap**. Receiving via `getText()` can likewise materialize a massive `String`.

For huge binary payloads/files, use streams; for text data needing a schema, you can UTF-8 encode as streaming bytes and specify `contentType`, `schemaVersion`, and checksum. Do not treat that as equivalent to a JMS `TextMessage` if consumers expect the `TextMessage` API type.

## 4. Broker configuration: protecting the large-messages directory

In Artemis's `etc/broker.xml`, inside `<core>`, pay attention to these data paths:

~~~xml
<!-- Fragment: place elements in valid position/order
     per the schema of your running Artemis version. -->
<persistence-enabled>true</persistence-enabled>
<bindings-directory>data/bindings</bindings-directory>
<journal-directory>data/journal</journal-directory>
<paging-directory>data/paging</paging-directory>
<large-messages-directory>data/large-messages</large-messages-directory>
~~~

When running in containers, **all required data directories** must reside on durable storage or be managed under the environment's persistence strategy. Never put `data/large-messages` on an ephemeral volume while keeping a durable journal on another volume and expect persistent messages to survive restarts.

An anycast address and queue for the lab:

~~~xml
<addresses>
  <address name="files.in">
    <anycast>
      <queue name="files.in" durable="true"/>
    </anycast>
  </address>
</addresses>
~~~

This configuration **pre-declares** the queue; Core consumers read from queue `files.in`, and producers send to address `files.in`. Grant appropriate permissions to the test user.

### 4.1. Protecting disk space

Large-message bodies generate I/O and consume real disk space. When designing:

- Monitor total usage of the large-messages directory and its growth/shrink rate.
- Keep headroom for journal, paging, logs, transactions, and recovery operations.
- Enable free-disk alerts and cap concurrent uploads.
- Define retention/TTL, DLQ policies, and who is authorized to delete/replay messages.
- Protect sensitive payloads with ACLs, encryption at rest, and appropriate backup policies.

**Never delete files directly inside `large-messages-directory` to reclaim space.** The broker holds references in the journal/queues; manual deletion can strip bodies from messages or break recovery. Identify the root cause—backlog, un-ACKed subscriptions, DLQ, expiry, or orphans—and use version-supported administrative procedures.

### 4.2. Address paging is configured independently

Example address holding many pending files:

~~~xml
<address-settings>
  <address-setting match="files.in">
    <max-size-bytes>268435456</max-size-bytes>
    <address-full-policy>PAGE</address-full-policy>
    <dead-letter-address>DLQ</dead-letter-address>
  </address-setting>
</address-settings>
~~~

`max-size-bytes=268435456` (256 MiB) is an **address size-management threshold per Artemis semantics**, **not** a 256 MiB file upload cap, not the maximum allowed single message size, and not the threshold to enter large-message mode.

The snippet above assumes `DLQ` already exists with valid routing if dead-lettering is used. Do not copy the fragment without a `DLQ` address in a real configuration.

## 5. `minLargeMessageSize` threshold is a client/protocol decision

With the Artemis Core client, you can configure `ServerLocator`:

~~~java
// Fragment: call before creating ClientSessionFactory/session.
ServerLocator locator = ActiveMQClient.createServerLocatorWithoutHA(
        transportConfiguration);
locator.setMinLargeMessageSize(128 * 1024); // 128 KiB
~~~

Points to understand:

1. This is the **threshold** routing a message to the client's large-message path, not a cap blocking messages above the threshold.
2. Typical default is **100 KiB**, but verify your Artemis version, client factory, and protocol before assuming.
3. Other protocols like AMQP have their own encodings, streaming/large-message mechanisms, and settings; `setMinLargeMessageSize` on Core client **does not automatically configure AMQP/OpenWire/MQTT clients**.
4. Lowering the threshold turns more messages into large messages: this can ease heap pressure at the cost of extra metadata/file/I/O overhead.
5. Raising the threshold keeps moderately large bodies in regular buffers longer. Never tune by guesswork.

### 5.1. Stream API and threshold are related but not identical

Calling `setBodyInputStream(InputStream)` declares a streamed body source to the Core client. It is the API for sending large messages without materializing the entire body. Meanwhile, the threshold governs the client's decision when message bodies are built via standard APIs.

**Do not assume setting a threshold turns `Files.readAllBytes()` into streaming.** Memory already allocated before `send()` cannot be undone by the broker.

## 6. Core API: streaming a file from `InputStream`

This hands-on uses the Maven dependency **`org.apache.activemq:artemis-core-client`** matched to your Artemis broker/BOM version and a compatible JDK. The Java programs below use the **Artemis Core protocol**, not the standard JMS API.

Lab prerequisites:

- Artemis broker at `127.0.0.1:61616` with a Core protocol acceptor.
- User `app` with lab password `lab-secret` and send/consume permissions.
- Durable address/queue `files.in` as in section 4.
- Any source file; test from 20 KiB, then 20 MiB, and over 1 GiB if disk allows.
- Persistent broker data volume and broker/disk metrics enabled for observation.

### 6.1. Creating a transacted Core connection

In the following example, connection creation uses:

~~~java
Map<String, Object> params = new HashMap<>();
params.put("host", "127.0.0.1");
params.put("port", 61616);

TransportConfiguration connector =
        new TransportConfiguration(
                NettyConnectorFactory.class.getName(), params);

ServerLocator locator =
        ActiveMQClient.createServerLocatorWithoutHA(connector);

locator.setMinLargeMessageSize(128 * 1024);

ClientSessionFactory sessionFactory = locator.createSessionFactory();

// xa=false, autoCommitSends=false, autoCommitAcks=false,
// preAcknowledge=false, ackBatchSize=0.
ClientSession session = sessionFactory.createSession(
        "app", "lab-secret",
        false, false, false, false, 0);
~~~

With `autoCommitSends=false`, the sender must call `session.commit()`. With `autoCommitAcks=false`, the consumer must call `message.acknowledge()` and `session.commit()`. Parameter names and overloads match the Artemis Core API; if your project uses an older or newer version, check the API and BOM before compiling.

### 6.2. Complete sender program: `ArtemisLargeSender.java`

The program computes the file's SHA-256 in **one buffered pass**, then opens a second `InputStream` to stream the body. This reads the file twice but **never holds the entire file in heap**.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HashMap;
import java.util.Map;

import org.apache.activemq.artemis.api.core.TransportConfiguration;
import org.apache.activemq.artemis.api.core.client.ActiveMQClient;
import org.apache.activemq.artemis.api.core.client.ClientMessage;
import org.apache.activemq.artemis.api.core.client.ClientProducer;
import org.apache.activemq.artemis.api.core.client.ClientSession;
import org.apache.activemq.artemis.api.core.client.ClientSessionFactory;
import org.apache.activemq.artemis.api.core.client.ServerLocator;
import org.apache.activemq.artemis.core.remoting.impl.netty.NettyConnectorFactory;

public final class ArtemisLargeSender {
    private static final String ADDRESS = "files.in";

    public static void main(String[] args) throws Exception {
        if (args.length != 2 ||
                !args[1].matches("[A-Za-z0-9_-]{1,80}")) {
            throw new IllegalArgumentException(
                    "Usage: ArtemisLargeSender <filePath> <blobId>");
        }

        Path source = Paths.get(args[0]);
        String blobId = args[1];
        long size = Files.size(source);
        String digest = sha256Base64(source);

        Map<String, Object> params = new HashMap<>();
        params.put("host", "127.0.0.1");
        params.put("port", 61616);

        TransportConfiguration connector = new TransportConfiguration(
                NettyConnectorFactory.class.getName(), params);
        ServerLocator locator =
                ActiveMQClient.createServerLocatorWithoutHA(connector);

        ClientSessionFactory factory = null;
        ClientSession session = null;
        ClientProducer producer = null;
        try {
            locator.setMinLargeMessageSize(128 * 1024);
            factory = locator.createSessionFactory();
            session = factory.createSession(
                    "app", "lab-secret",
                    false, false, false, false, 0);
            producer = session.createProducer(ADDRESS);

            ClientMessage message = session.createMessage(true); // durable
            message.putStringProperty("blobId", blobId);
            message.putLongProperty("blobSize", size);
            message.putStringProperty("blobSha256", digest);

            // Never call readAllBytes(): body is read solely via stream.
            try (InputStream input = Files.newInputStream(source)) {
                message.setBodyInputStream(input);
                producer.send(message);
                session.commit(); // Confirm publish only after commit succeeds.
            }

            System.out.println("COMMIT_CONFIRMED blobId=" + blobId
                    + " size=" + size + " sha256=" + digest);
        } finally {
            if (producer != null) producer.close();
            if (session != null) session.close();
            if (factory != null) factory.close();
            locator.close();
        }
    }

    private static String sha256Base64(Path path) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] buf = new byte[64 * 1024];
        try (InputStream in = Files.newInputStream(path)) {
            int n;
            while ((n = in.read(buf)) != -1) {
                if (n > 0) md.update(buf, 0, n);
            }
        }
        return Base64.getEncoder().encodeToString(md.digest());
    }
}
~~~

**Analysis:**

- `session.createMessage(true)` creates a **durable** Core API message. Pair it with a durable queue, broker persistence, and `commit()` to test durability under the appropriate failure model.
- `setBodyInputStream(input)` is what distinguishes this from loading the whole file into a `byte[]`.
- `producer.send(message)` transmits content via the Core large-message path; `session.commit()` completes the local send transaction.
- `blobId` is a **stable business identifier**. Retrying the same file must reuse the exact same `blobId` and checksum; never rely on broker-generated message IDs for deduplication.
- If `send/commit` times out or loses reply, the producer cannot be sure the broker did not receive it. Retries must keep the blob ID, and consumers must handle duplicates safely.
- This code omits retries, failover, and queue provisioning to keep focus on streaming. Production requires error classification, timeouts, outbox, and proper operations.
- Never hard-code real credentials; the secret here is strictly for the lab.

**Note on file mutation during send:** checksum and body are read in two passes. If the source file changes between passes, the checksum may no longer match. Production should send from an immutable/snapshot file or lock/version the file before hashing and uploading.

## 7. Core API: receiving via `OutputStream` and ACKing only after saving

Artemis Core provides `ClientMessage.saveToOutputStream(OutputStream)` to **write the body into an output stream**. This is a synchronous call suitable for the lab; some other Artemis async output-stream APIs require waiting for completion before ACKing.

Receiver goals:

1. Receive the message from queue `files.in`.
2. Read `blobId`, size, and SHA-256 from properties.
3. Stream the body into a temporary file, **never allocating a `byte[]` sized to the file**.
4. Verify length and checksum.
5. Move the file to its final name atomically where supported by the filesystem.
6. Once the file is ready, call `acknowledge()` and `session.commit()`.
7. If the message is redelivered, verify whether the final file already exists with the matching hash so **no second write/side effect occurs**.

### 7.1. Complete receiver program: `ArtemisLargeReceiver.java`

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.security.DigestOutputStream;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HashMap;
import java.util.Map;

import org.apache.activemq.artemis.api.core.TransportConfiguration;
import org.apache.activemq.artemis.api.core.client.ActiveMQClient;
import org.apache.activemq.artemis.api.core.client.ClientConsumer;
import org.apache.activemq.artemis.api.core.client.ClientMessage;
import org.apache.activemq.artemis.api.core.client.ClientSession;
import org.apache.activemq.artemis.api.core.client.ClientSessionFactory;
import org.apache.activemq.artemis.api.core.client.ServerLocator;
import org.apache.activemq.artemis.core.remoting.impl.netty.NettyConnectorFactory;

public final class ArtemisLargeReceiver {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: ArtemisLargeReceiver <outputDirectory>");
        }
        Path outputDir = Paths.get(args[0]);
        Files.createDirectories(outputDir);

        Map<String, Object> params = new HashMap<>();
        params.put("host", "127.0.0.1");
        params.put("port", 61616);
        TransportConfiguration connector = new TransportConfiguration(
                NettyConnectorFactory.class.getName(), params);
        ServerLocator locator =
                ActiveMQClient.createServerLocatorWithoutHA(connector);

        ClientSessionFactory factory = null;
        ClientSession session = null;
        ClientConsumer consumer = null;
        try {
            locator.setMinLargeMessageSize(128 * 1024);
            factory = locator.createSessionFactory();
            session = factory.createSession(
                    "app", "lab-secret",
                    false, false, false, false, 0);
            consumer = session.createConsumer("files.in");
            session.start();

            ClientMessage message = consumer.receive(15_000L);
            if (message == null) {
                System.out.println("NO_MESSAGE_WITHIN_TIMEOUT");
                return;
            }

            try {
                processLargeBody(message, outputDir);
                message.acknowledge();
                session.commit(); // ACK confirmed inside Core transaction.
            } catch (Exception problem) {
                try {
                    session.rollback(); // Allow broker to redeliver per policy.
                } catch (Exception rollbackFailure) {
                    problem.addSuppressed(rollbackFailure);
                }
                throw problem;
            }
        } finally {
            if (consumer != null) consumer.close();
            if (session != null) session.close();
            if (factory != null) factory.close();
            locator.close();
        }
    }

    private static void processLargeBody(
            ClientMessage message, Path directory) throws Exception {
        String blobId = message.getStringProperty("blobId");
        long expectedSize = message.getLongProperty("blobSize");
        String expectedHash = message.getStringProperty("blobSha256");

        if (blobId == null || !blobId.matches("[A-Za-z0-9_-]{1,80}")
                || expectedSize < 0 || expectedHash == null) {
            throw new IllegalArgumentException("Invalid blob metadata");
        }

        Path target = directory.resolve(blobId + ".bin");

        // Redelivery after target file was created, when prior ACK was lost.
        if (Files.exists(target)) {
            if (Files.size(target) != expectedSize
                    || !sha256Base64(target).equals(expectedHash)) {
                throw new IllegalStateException(
                        "Same blobId but different content: " + blobId);
            }
            System.out.println("ALREADY_SAVED blobId=" + blobId);
            return;
        }

        Path temp = Files.createTempFile(
                directory, blobId + "-", ".part");
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");

            try (OutputStream out = new DigestOutputStream(
                    Files.newOutputStream(temp), md)) {
                // Stream to file without materializing the entire body.
                message.saveToOutputStream(out);
            }

            String actualHash =
                    Base64.getEncoder().encodeToString(md.digest());

            if (Files.size(temp) != expectedSize
                    || !actualHash.equals(expectedHash)) {
                throw new IllegalStateException(
                        "Size or checksum mismatch for " + blobId);
            }

            // Lab requires same filesystem supporting atomic move.
            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);

            System.out.println("SAVED blobId=" + blobId
                    + " size=" + expectedSize);
        } finally {
            Files.deleteIfExists(temp);
        }
    }

    private static String sha256Base64(Path path) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] buf = new byte[64 * 1024];
        try (InputStream in = Files.newInputStream(path)) {
            int n;
            while ((n = in.read(buf)) != -1) {
                if (n > 0) md.update(buf, 0, n);
            }
        }
        return Base64.getEncoder().encodeToString(md.digest());
    }
}
~~~

**Limitations of this example:**

- This is a single-threaded receiver for the lab. In production with multiple receivers possibly writing the same `blobId`, you need **conditional create / unique constraints / distributed locks**—not just checking `Files.exists()` before moving.
- `ATOMIC_MOVE` may not be supported on your filesystem or object storage; if unsupported, the example fails loudly rather than silently falling back to a non-atomic move. Production needs staging-write and publish semantics appropriate for its storage.
- Closing the output stream and performing an atomic move **do not automatically guarantee power-loss durability on the filesystem**; if target file durability is required, add appropriate fsync/persistence guarantees and test on real hardware.
- If the app crashes after move but before `session.commit()`, the broker can redeliver the message; the `ALREADY_SAVED` branch uses the same `blobId` + SHA-256 to ACK without rewriting.
- If `session.commit()` throws due to a lost reply, calling `rollback` on the client **cannot prove the ACK/commit did not already take effect on the broker**.
- `.part` files can remain after sudden crashes (bypassing `finally`); run an age-based temp-file cleanup job while watching active retries, never deleting verified final files.
- If metadata is repeatedly malformed/corrupt, enforce redelivery limits and DLQ; never hot-loop retries forever.
- SHA-256 in the example verifies **data integrity**, not sender authenticity. Use TLS/auth/authorization and signatures if origin trust is required.

## 8. Running the lab: verifying real streaming and persistence across restart

Once your project has the matching Core client dependency and full classpath:

~~~text
ArtemisLargeSender <sourceFile> blob-001
ArtemisLargeReceiver <outputDirectory>
~~~

These are **program arguments**, not built-in shell commands. Run via your IDE, Maven Exec, or `java -cp ... ArtemisLargeSender` after compiling.

Recommended test sequence:

1. Create a test file **over 128 KiB** with verifiable contents; record its size and SHA-256 on the producer side.
2. Start the lab Artemis broker with `files.in` and a valid large-messages directory.
3. Run the sender; wait for `COMMIT_CONFIRMED`.
4. Observe the pending message in the queue and disk usage of `large-messages-directory`.
5. **Do not run the receiver yet**; restart the broker reusing the entire data directory (journal, bindings, paging, large messages), without resetting volumes.
6. Run the receiver; compare size and SHA-256, and check target file `blob-001.bin`.
7. Run the receiver again once the queue is ACKed; expect `NO_MESSAGE_WITHIN_TIMEOUT` unless other messages exist.
8. Record upload/download speed, heap, disk, queue pending/delivering, and storage file changes.

**Valid conclusion:** Large files were streamed and received intact across a restart under the tested failure model. **Invalid conclusion:** The system already has HA, cannot lose files on disk failure, or all brokers/protocols support the same API.

### 8.1. Heap test to refute the `readAllBytes()` design

Keep the JVM heap well below the test file size (e.g., 256 MiB heap with a 1 GiB file, if the test machine has enough disk). Compare:

- `readAllBytes()` design: prone to OOM on the producer.
- Core `setBodyInputStream()` design: expected to upload without allocating a 1 GiB byte array.
- Core `saveToOutputStream()` design: expected to write by stream without allocating a 1 GiB array on the receiver.

Do not claim heap **never increases**: the client still allocates buffers, metadata, compression, and thread state. Measure actual `heap used`, GC pauses, and peak memory with your JDK's profiling tools.

## 9. Comparing JMS `BytesMessage` vs. Artemis Core streaming

| Approach | Application memory | Contract / limitations |
|---|---|---|
| `TextMessage.setText(giantString)` | Large `String` in heap | Not streaming from file even if broker handles large message |
| `BytesMessage.writeBytes(entireByteArray)` | Needs full-file `byte[]` | Easily OOMs on very large files |
| Looping `BytesMessage.writeBytes(buffer)` | App uses small buffer in file-read loop | Provider may accumulate the entire body; **no guarantee of end-to-end streaming** |
| `BytesMessage.readBytes(buffer)` | App reads in chunks | Helps consumer processing code, but verify whether client materialized the body beforehand |
| **Core `setBodyInputStream()`** | Body sourced from stream | Dedicated API for Artemis sender-side large-message streaming |
| **Core `saveToOutputStream()`** | Body written to target stream | Dedicated receiver-side API suited for large files |

JMS is the standard API for interoperability, whereas Core API is Artemis-specific. If you must stay on JMS, verify the **streaming extensions of your exact Artemis JMS client/version** or design the JMS message to carry **URI + checksum + metadata** while the actual file lives in dedicated object storage.

**Do not mix `javax.jms` and `jakarta.jms` haphazardly.** Different Artemis/client versions and frameworks use different namespaces, while the Core API in these examples does not use JMS message interfaces.

### 9.1. Why is "message contains URI to object storage" also a solid option?

For multi-GiB files, the architecture can opt for:

~~~json
{
  "eventId": "file-2026-001",
  "objectUri": "s3://private-bucket/files/2026/001",
  "sizeBytes": 2147483648,
  "sha256": "<base64-digest>",
  "contentType": "application/octet-stream"
}
~~~

Here the JMS event carries only small metadata; workers fetch the file directly from object storage using their credentials. This relieves disk/replication pressure on the broker, while introducing requirements for **retention, URL authorization, object immutability, checksums, garbage collection, and consistency between object storage and messages**. URIs should not embed permanent access tokens.

This is an **architectural choice**, not a sign that Artemis large messages are unsuitable: if you want the broker to manage both the body and queue/ACK lifecycles together, Core large-message streaming is a valid solution.

## 10. Large-message file lifecycle and cleanup timing

A large message passes through stages:

~~~mermaid
stateDiagram-v2
    [*] --> Uploading: Producer streams body
    Uploading --> Queued: valid send/commit
    Uploading --> Aborted: upload/transaction failed
    Queued --> Delivering: Consumer receives
    Delivering --> Queued: rollback/reconnect
    Delivering --> Completed: ACK/commit
    Queued --> Expired: TTL expired
    Queued --> DeadLettered: DLQ policy
    Completed --> CleanupEligible: No remaining references
    Expired --> CleanupEligible: If not retained in expiry queue
    DeadLettered --> CleanupEligible: After DLQ holds no remaining reference
    CleanupEligible --> [*]: Broker cleans body data
    Aborted --> [*]: Broker cleans aborted upload data
~~~

This is a **conceptual model**, not internal Artemis state names or a guarantee of garbage-collection timing.

Events affecting body retention:

- The message is still pending in a queue.
- The message was dispatched but not yet ACKed.
- Receive transaction has not committed and may roll back.
- Multicast created multiple queue references.
- The message moved to a DLQ or expiry queue per policy.
- A snapshot/backup needs consistent data.
- Broker cleanup runs asynchronously relative to application calls.

**Do not use remaining files in the large-messages directory right after an ACK as proof of a memory leak.** Observe over sufficient time alongside queue reference counts and broker metrics before concluding. Conversely, unbounded file growth alongside growing backlogs signals a capacity issue to address.

## 11. Transactions, ACKs, and redelivery with large bodies

Large messages **do not introduce a completely new transaction model**: send/receive still follow the provider's Core/JMS boundaries.

### 11.1. Producer commit does not mean the consumer has saved the file

~~~text
SENDER:
  InputStream -> producer.send()
  -> session.commit()
  -> message confirmed by broker

RECEIVER:
  receive()
  -> saveToOutputStream(temp)
  -> checksum/size PASS
  -> durably publish final file per storage contract
  -> message.acknowledge()
  -> session.commit()
~~~

If the producer loses the `commit()` response after the broker persisted it, a retry may create two large messages with the same `blobId`. In Artemis, duplicate detection IDs like `_AMQ_DUPL_ID` can filter duplicates within cache bounds, **but consumers still need idempotency**.

### 11.2. Crash after writing the file, before ACK

~~~text
Receiver gets blob-001
-> file blob-001.bin created with valid checksum
-> process crashes before ACK/commit
-> broker redelivers same message
-> receiver finds blob-001.bin and matching checksum
-> ACKs/commits without rewriting the file
~~~

This is why the receiver uses `blobId` + checksum and checks the target file upon redelivery. Relying only on `JMSMessageID` or Core message ID could break idempotency if a producer retries by sending a new message.

### 11.3. Crash while writing the file

If the receiver dies mid-`saveToOutputStream()`:

- The `.part` file may contain an incomplete body.
- Because the message was not ACKed, the broker can redeliver per policy.
- On the next attempt, the receiver creates a fresh temp file and verifies checksum before publishing.
- Cleanup jobs delete only sufficiently aged **temp files** after confirming no active writer remains.

**Never ACK before the stream finishes and the output data has been successfully written.** With an **asynchronous** output-stream API, wait for the provider's completion signal; otherwise, the ACK may reach the broker before the target file has the complete body.

### 11.4. External data sinks are outside broker transactions

Broker `session.commit()` does not wrap local filesystem/S3/SQL operations into a single transaction. To achieve "a blob is published once," design contracts at the storage and business layers: temporary objects, checksums, atomic publish/conditional PUT, inbox/unique keys, and retries with the same ID.

## 12. Performance, backpressure, and resource limits

Streaming reduces **per-message-size heap pressure**, but does not make large bodies "free":

| Resource | Issue when transferring large messages | How to control |
|---|---|---|
| Broker disk | Large body files; queue backlogs retain references | Capacity/headroom, proper retention/TTL, drain backlogs |
| Network | Long uploads/downloads, bandwidth contention | Rate limits, concurrent transfer caps, budgeted timeouts |
| CPU | Compression, checksums, TLS encryption | Measure CPU, cap concurrency if CPU saturates |
| Client heap | Buffers, concurrent transfers | Streaming APIs, concurrency limits, never materialize bodies |
| Journal/paging | Metadata, queue references, backlogs | Monitor journal/paging, never confuse paging with threshold |
| Consumer latency | One large file ties up a worker for a long time | Appropriately sized pools, separate large/small queues if needed |
| Retries | Re-uploading consumes bandwidth and can create duplicates | Stable event/blob IDs, backoff, idempotency |
| Storage recovery | Backups missing large-message bodies | Consistent snapshots, restore drills, checksum verification |

### 12.1. Simple capacity estimation

Suppose the average message body is **500 MiB** with 300 pending messages; raw bodies alone require:

\[
300 \times 500\ \mathrm{MiB} = 150{,}000\ \mathrm{MiB} \approx 146.5\ \mathrm{GiB}.
\]

This **excludes** journal, paging, metadata, replication, backup copies, temp files, DLQs, and filesystem overhead. In design, reserve extra headroom and measure actual usage.

If ingress throughput exceeds consumers' ability to release references, disk usage can climb continuously even while broker heap stays flat. Never treat "no OOM" as proof the system is sustaining load.

### 12.2. Tuning thresholds and compression

A tuning workflow:

1. Collect a message size histogram (p50/p95/p99, max).
2. Measure producer/consumer heap and GC with the largest real body sizes.
3. Choose an appropriate large-message threshold for your client and protocol.
4. Measure file/I/O overhead if lowering the threshold.
5. If enabling large-message compression on supported clients/providers, measure CPU, network, and end-to-end time; do not assume compression helps JPEG/ZIP or already-compressed data.
6. Measure free disk, paging, journal, and latency as concurrent uploads increase.
7. Inject broker/client faults mid-stream rather than measuring only happy paths.

**A threshold suited for 20 MiB files may not suit millions of 150 KiB messages per second.** Balance file/metadata overhead against heap and network pressure.

## 13. Fault injection and verification tests

### Test A — File larger than heap

- Use a 1 GiB file with producer heap smaller than the file (e.g., 256 MiB) in a lab with sufficient disk.
- Sender uses `setBodyInputStream()`; receiver uses `saveToOutputStream()`.
- Record peak heap, GC, duration, and SHA-256.
- Do not claim "zero allocations"; verify **no 1 GiB `byte[]` is needed**.

### Test B — Kill producer mid-upload

- Upload a large message over a throttled network in a test environment.
- Kill the producer before commit.
- Verify the broker **does not deliver an incomplete body as a valid message**.
- Observe temp/orphan files and cleanup behavior; never manually delete internal files.
- Retry with the same `blobId` once broker/client stabilize.

### Test C — Restart broker after commit before consume

- Send and confirm `COMMIT_CONFIRMED`.
- Do not let the consumer ACK.
- Restart the broker using the **exact same journal, bindings, and large-messages directory**.
- Receive and verify size and checksum.

This test proves durability under process restart, **not** disk failure or HA.

### Test D — Kill receiver while streaming to disk

- Use a file large enough that receiving takes several seconds.
- Kill the receiver; observe that `.part` may remain and the message is not ACKed.
- Start a new receiver; verify complete output file and ACK.
- Verify no corrupted target file exists as success criteria.

### Test E — Kill receiver after publishing file before JMS commit

- Inject a fault right after `Files.move`, before `session.commit()`.
- The broker can redeliver.
- On retry, the receiver sees `blobId`/checksum already saved, skips rewriting or repeating business side effects, and ACKs.

### Test F — Two queues referencing the same large message

- Send a large message to a multicast address with two durable queues.
- Consumer A ACKs; consumer B does not ACK.
- Do not conclude the body must vanish immediately from `large-messages-directory`; **B still needs the data**.
- After B finishes, observe references and cleanup per broker version.

### Test G — Broker disk nearing full

- Test only on a lab broker; cap test volume size and enable monitoring.
- Upload enough to trigger backpressure/I/O warnings.
- Measure producer latency, errors, queue backlog, free disk, paging, and recoverability.
- Never let production disks fill up or intervene by manually deleting large-message files.

## 14. Misconceptions and corrections

| Misconception | Accurate analysis |
|---|---|
| "A 2 GiB file just needs `BytesMessage.writeBytes(readAllBytes(...))`." | Allocates 2 GiB on Java side before Artemis can stream |
| "Enabling `minLargeMessageSize` turns all code into streaming." | Threshold cannot fix a `String`/`byte[]` the app already allocated |
| "Large message is paging." | Large-message handles **individual bodies**; paging handles **address backlogs** |
| "`max-size-bytes` is the max size of a single file." | It is an address management policy, not a file-size limit |
| "Once one queue ACKs, the body file must delete immediately." | Other references, DLQ/subscriptions, or pending cleanup may remain |
| "Artemis `TextMessage` never uses much heap." | App can still build/read giant `String`s even if broker streams underneath |
| "Copying only the journal is enough backup." | Large-message files, bindings, paging, and related state must also be protected consistently |
| "Once Core `saveToOutputStream()` returns, the file survives power loss." | Closing an output stream does not imply fsync/storage durability |
| "Successful streaming means JMS ACKed." | ACK/commit is a separate step after saving and verifying |
| "Producer retrying the same file cannot create duplicates." | Commit reply can be lost; use `blobId` + idempotency |
| "You can delete broker large-message files to free disk." | Can break references actively managed by the broker |
| "Artemis Core API and JMS `BytesMessage` share the same streaming contract." | Standard JMS API does not guarantee internal streaming I/O like Core extensions |
| "Large messages should always be used right away." | Carries disk/transfer/recovery costs; huge files often fit object store + metadata messages better |

## 15. Worked scenarios

### A — 128 KiB threshold, producer already called `readAllBytes()`

Producer reads a 600 MiB file into a byte array and creates a JMS `BytesMessage`. Client sets large-message threshold to 128 KiB.

**Answer:** The threshold may make the provider transmit using the large-message path, but **cannot undo the 600 MiB byte array** the producer already allocated. Streaming APIs must be used starting from reading the file.

### B — Send succeeded, receiver crashes before ACK

Receiver wrote the file and SHA-256 PASSED, but crashed before `session.commit()`. After restart, the same blob is redelivered.

**Answer:** This is valid redelivery. Use a stable blob ID and check whether the published file already exists with matching checksum; if it matches, ACK without repeating side effects.

### C — Broker still has journal but lost large-messages directory

Persistent broker journal stayed on volume A; `large-messages-directory` on ephemeral volume B was wiped on deploy.

**Answer:** Journal/queue references may remain while bodies are missing. Flawed storage/backup design. Protect a **consistent set of broker data**; never assume "journal intact" means large message bodies are intact.

### D — Uploading 200 files of 500 MiB each

Counting raw bodies only, how much capacity is needed?

**Answer:** `200 × 500 MiB = 100,000 MiB ≈ 97.7 GiB`. Also reserve headroom for journal, paging, filesystem overhead, replication, backups, and backlog growth.

### E — Multicast two queues, one un-ACKed

A large message routes to queues Billing and Archive. Billing ACKs; Archive is offline.

**Answer:** The message body is still needed by Archive, so **do not expect immediate file deletion**. Only once no references remain and broker cleanup runs is the data eligible for deletion.

### F — Core vs. JMS: which API to choose?

An application must transfer 4 GiB files from disk to broker and back with a 512 MiB heap, without needing interoperability with other JMS providers.

**Answer:** Core `ClientMessage.setBodyInputStream()` and `saveToOutputStream()` are the right choice to avoid holding the whole body in heap. If JMS is mandated, verify streaming extensions on your exact client or adopt object storage + JMS metadata.

## 16. Pre-use checklist for Artemis large messages

- [ ] Distinguished **body size**, **backlog size**, and **client threshold**?
- [ ] Input stream reads file directly without `readAllBytes()` or giant `getText()`?
- [ ] Output stream writes to a temp file and verifies checksum/size before publishing?
- [ ] Messages carry a `blobId`/event ID stable across retries, with idempotent consumers?
- [ ] Durable sends + commits and ACKs/commits happen after appropriate receiver processing?
- [ ] Concurrent upload/download caps, timeouts, rate limits, and backpressure configured?
- [ ] Broker `large-messages-directory` lives on durable storage alongside related journal/bindings/paging state?
- [ ] No script deletes large-message files still referenced by the broker?
- [ ] Metrics cover free disk, backlog, transfer duration, heap/GC, DLQ/expiry, and checksum errors?
- [ ] Tested producer crashes, consumer crashes before ACK, broker restarts, and disk pressure?
- [ ] Threshold chosen per **protocol/client version**, not copied from Classic configs?
- [ ] Consistent backup/restore strategy in place and tested via restore drills?
- [ ] Evaluated object storage + metadata messages if file sizes and retention exceed broker goals?
- [ ] When saving final files, `ATOMIC_MOVE`/fsync and differences between filesystem and JMS transactions are understood?

## 17. Conclusion

Artemis large messages solve the problem of **transferring and storing large bodies without keeping the full body in client or broker heap**. With the Artemis Core API, `setBodyInputStream()` lets producers read files as streams, while `saveToOutputStream()` lets consumers write files as streams. However, the `minLargeMessageSize` threshold, body storage directory, paging, and cleanup timing are **separate concepts**.

A practical design goes beyond avoiding OOM: it requires **explicit send commits, checksum/size verification, temp files + safe publishing, ACKs after processing, idempotency via blob IDs**, disk capacity planning, and consistent backups. When payloads are massive or need flexible retention outside the broker, **object storage + JMS metadata** is also worth considering. Correctness lives across the **entire transfer, storage, and recovery pipeline**, not in a single "large message" flag.
