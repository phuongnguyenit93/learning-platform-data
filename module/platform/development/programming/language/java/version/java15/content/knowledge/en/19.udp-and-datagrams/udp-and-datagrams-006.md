# Receive Buffers, Packet Length, and Data Truncation When Receiving UDP in Java

> Topic: UDP and Datagrams. The content applies to Java 15 and modern Java versions; examples use `java.net` and `java.nio` APIs that remain supported. The focus is the actual number of bytes received, buffer limits, and handling oversized datagrams.

## 1. UDP Receives Per Datagram, Not Per Byte Stream

UDP is a datagram-oriented protocol: each `send` call by the sender creates a separate UDP message. When the receiver calls `DatagramSocket.receive(DatagramPacket)`, the call takes **one** waiting datagram, copies its data into the packet's buffer, and provides the source address/port.

- UDP preserves **datagram boundaries**, unlike TCP which is a byte stream. Two consecutively sent datagrams are not merged into a single message within one `receive` call.
- UDP **does not guarantee** that a datagram arrives, arrives in order, or arrives only once. The application must design acknowledgment, sequence numbering, duplicate detection, or retransmission mechanisms if needed.
- **If a datagram exceeds the receive capacity configured in `DatagramPacket`, the excess is discarded.** The excess does not wait for the next `receive` call; the next call receives another datagram if one exists.
- A datagram can have a **0-byte** payload; length 0 does not mean the socket is closed.

Example: the sender transmits `"cat"` (3 bytes) followed by `"abcdefghij"` (10 bytes). A receiver using a packet with a 6-byte capacity observes two receives yielding `"cat"` and `"abcdef"`. The four bytes `"ghij"` are not received on a third call.

## 2. Distinguishing Three Easily Confused Types of "Buffer/Length"

| Concept | Practical Meaning | How to Inspect or Configure |
| --- | --- | --- |
| Application byte array | Java memory region storing copied data, measured in bytes | `byte[] buffer = new byte[2048]`, `buffer.length` |
| `DatagramPacket` length used for receiving | **Before** `receive`: max bytes allowed to be copied into the packet starting from offset; **after** `receive`: actual bytes copied | `new DatagramPacket(buffer, offset, length)`, `setLength(length)`, `getLength()` |
| OS socket receive buffer | Queue/buffer capacity for datagrams arriving at the socket before the application reads them; distinct from the byte array passed into a single `receive` | `setReceiveBufferSize`, `getReceiveBufferSize`, or socket option `SO_RCVBUF` |

Two numbers most commonly conflated:

```java
byte[] buffer = new byte[1024];
DatagramPacket packet = new DatagramPacket(buffer, 128);
```

In this example, `buffer.length == 1024`, yet the data limit for **a single receive into the packet is 128 bytes**. A 200-byte datagram is truncated to at most 128 bytes even though the array has plenty of room. That is because the second constructor parameter of `DatagramPacket` is the receive byte limit, not a hint about total array size.

Case with offset:

```java
byte[] buffer = new byte[100];
DatagramPacket packet = new DatagramPacket(buffer, 10, 40);
```

The valid data region after receiving lies between indices `getOffset()` (10) and `getOffset() + getLength() - 1`; the maximum bytes for this receive is 40, **not** 100 or 90. Validity constraints for this configuration are `0 <= offset`, `0 <= length`, and `offset + length <= buffer.length`.

## 3. What Actually Happens When a Datagram Exceeds the Limit?

Suppose the array is 8 bytes, offset = 0, receive limit = 8 bytes:

| Bytes Sent by Sender | `getLength()` After Receive | Data Retained by Receiver | Conclusion |
| ---: | ---: | --- | --- |
| 3 | 3 | All 3 bytes | Not truncated by buffer |
| 8 | 8 | All 8 bytes | Exact fit |
| 12 | 8 | First 8 bytes | Last 4 bytes discarded |

Crucial point: **`getLength() == 8` in both of the last two cases.** The `DatagramPacket` API does not expose a "truncated" flag or the original length of a truncated datagram. Looking only at an 8-byte receive result **cannot distinguish** an exact-fit packet from a truncated one.

Do not call `receive` again to "pick up the remainder"; UDP provides no way to continue reading discarded bytes. If an application needs large messages, increase the receive limit per the *application protocol*, or design message fragmentation/reassembly and completeness checks at the application layer.

## 4. Runnable Java Example: Short Receive, Packet Reuse, and Truncation

This program sends three datagrams to itself over loopback on one machine, requiring no external server. The receiver's buffer is only 8 bytes. The `receiveAndPrint` method restores the receive limit before **each** reuse of `DatagramPacket`.

Create file `UdpBufferDemo.java`:

```java
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;

public class UdpBufferDemo {
    private static void send(
            DatagramSocket socket, InetAddress host, int port, String text)
            throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        socket.send(new DatagramPacket(data, data.length, host, port));
    }

    private static void receiveAndPrint(
            DatagramSocket socket, DatagramPacket packet, String label)
            throws IOException {
        // The previous receive modified packet.length.
        // Reset to remaining capacity starting from offset.
        packet.setLength(packet.getData().length - packet.getOffset());
        socket.receive(packet);

        String text = new String(
                packet.getData(),
                packet.getOffset(),
                packet.getLength(),
                StandardCharsets.UTF_8);

        System.out.println(
                label + ": bytes=" + packet.getLength() + ", text=" + text);
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();

        try (DatagramSocket receiver = new DatagramSocket(0, loopback);
             DatagramSocket sender = new DatagramSocket()) {
            receiver.setSoTimeout(3000);

            byte[] buffer = new byte[8];
            DatagramPacket packet =
                    new DatagramPacket(buffer, buffer.length);
            int port = receiver.getLocalPort();

            send(sender, loopback, port, "OK");
            receiveAndPrint(receiver, packet, "1");

            send(sender, loopback, port, "ABCDEFG");
            receiveAndPrint(receiver, packet, "2");

            send(sender, loopback, port, "ABCDEFGHIJKL");
            receiveAndPrint(receiver, packet, "3");
        }
    }
}
```

Compile and run with JDK 17+ (also compatible with Java 15 syntax):

```bash
javac UdpBufferDemo.java
java UdpBufferDemo
```

Expected output when loopback datagrams arrive normally:

```text
1: bytes=2, text=OK
2: bytes=7, text=ABCDEFG
3: bytes=8, text=ABCDEFGH
```

Explanation:

1. `"OK"` takes 2 bytes; `getLength() == 2` even though `buffer.length == 8`.
2. Before the second receive, `setLength(8)` restores full capacity. Hence all 7 bytes `"ABCDEFG"` are preserved. If you forget to reset, the packet remains capped at 2 bytes from the previous turn and corrupts longer datagrams.
3. The third datagram contains 12 ASCII bytes, but only the first 8 bytes are copied; the four bytes `"IJKL"` are discarded. The receiver only sees length 8 and cannot tell from the receive API alone that the original packet was 12 bytes.

`setSoTimeout(3000)` prevents waiting forever if no packet arrives; expiration throws `SocketTimeoutException`. That is a timeout, not a truncation signal. `try-with-resources` automatically closes both sockets upon exiting the block.

## 5. Rules for Processing Received Bytes Correctly

Read data using the exact **offset and length** returned by the packet:

```java
String text = new String(
        packet.getData(),
        packet.getOffset(),
        packet.getLength(),
        StandardCharsets.UTF_8);
```

This snippet is only an excerpt from a program that already has `packet`, not a standalone program. Forms like `new String(packet.getData(), UTF_8)` are usually **wrong** when the array is larger than the datagram: they decode unused bytes or bytes left over from an earlier receive. `getData().length` is the array length, **not** the number of bytes just received.

When data is processed asynchronously or you will call `receive` again using the same array, copy the valid bytes before handing them off to another part of the program:

```java
byte[] stableCopy = java.util.Arrays.copyOfRange(
        packet.getData(),
        packet.getOffset(),
        packet.getOffset() + packet.getLength());
```

Without copying, the next receive can overwrite the array while earlier processing still references it.

For UTF-8 text, receive limits are measured in **bytes**, not Java characters. One Unicode character can occupy multiple bytes; cutting mid-sequence can produce malformed text or replacement characters. For binary content, validate format and length before parsing rather than automatically converting to `String`.

## 6. Reusing `DatagramPacket`: Remember to Restore `length`

`DatagramPacket` holds both data and the receive limit. `receive` updates `length` to the number of bytes copied. When reusing the same packet for the next datagram, call one of the following **before** `receive`:

- When offset = 0 and using the full array: `packet.setLength(packet.getData().length)`.
- When offset != 0: `packet.setLength(packet.getData().length - packet.getOffset())`, or set a fixed limit specified by the protocol.
- To change array/offset/limit together: `packet.setData(newBuffer, offset, allowedLength)`; or create a fresh `DatagramPacket` per turn.

Keep the two usage directions separate: before **sending**, `length` specifies how many bytes are placed on the network; after **receiving**, `getLength()` reflects how many bytes were copied into the buffer. If the same object is used for both sending and receiving, managing data direction and length requires extra care.

## 7. How Can You Detect a Truncated Datagram?

With standard `DatagramSocket.receive` and `DatagramPacket`, there is no absolute check based solely on `getLength()`. Rules:

- `getLength() < configured receive limit`: this datagram was not truncated due to lack of space in `DatagramPacket` on that receive.
- `getLength() == configured receive limit`: the packet may be an **exact fit** or **truncated**. Equality with the limit alone is inconclusive.
- `getLength() > configured receive limit`: not a valid outcome for that receive.

A more reliable design specifies the **maximum payload limit** and **message format** at the application layer:

1. For instance, if the protocol allows at most a 1024-byte payload: allocate enough space for the full valid header and payload, and reject messages exceeding the limit per specification.
2. Put a payload-length field in the header (e.g., an unsigned 2-byte integer in network byte order), then verify the received byte count matches `headerLength + declaredPayloadLength`. If fewer bytes arrived, report an incomplete message and drop it. The header itself must also be checked for sufficient bytes before reading.
3. For messages with application-defined sequence numbers or checksums/MACs, validate per specification to detect missing, duplicate, or corrupted data; checksums/MACs are only meaningful when properly designed and verified.
4. If a packet exceeds the agreed maximum size, do not infer or merge it with the next datagram. The sender must reduce size or use a message chunking/reassembly mechanism with IDs, ordering, memory limits, and timeouts.

A sender-declared length field helps detect missing bytes when declared **honestly and still readable**, yet it neither creates network guarantees nor stops a malicious sender from lying about length. Always bound sizes before allocating.

## 8. Do Not Confuse Application Limits with `SO_RCVBUF`

`DatagramSocket.setReceiveBufferSize(int)` adjusts the `SO_RCVBUF` hint for the OS socket buffer. It can affect queuing capacity when many datagrams arrive rapidly; actual values depend on the platform and can be read with `getReceiveBufferSize()`. It **does not** replace `byte[]` or `DatagramPacket.setLength()`.

For example:

- OS socket queue is large, yet `DatagramPacket` only permits receiving 128 bytes: a 500-byte datagram is still truncated when copied into the packet.
- Application array is large, yet the application processes slowly and the OS socket queue fills up: **entire datagrams may be dropped** before Java calls `receive`. Enlarging the application array does not fix queue overflow.

Java documentation also notes `SO_RCVBUF` is a hint; maximum receivable datagram size can depend on the implementation. Do not rely on an OS buffer value to guarantee all large datagrams will arrive intact.

## 9. What About `DatagramChannel` and `ByteBuffer`?

`DatagramChannel.receive(ByteBuffer)` is the current NIO API. It copies **one datagram** into the remaining space of `ByteBuffer`, from `position()` to `limit()`. If `remaining()` is smaller than the datagram, **the excess is silently discarded**, just like insufficient capacity in `DatagramPacket`.

The snippet below assumes `channel` is an open, bound `DatagramChannel`; this is an excerpt inside a receive loop, not a standalone program:

```java
java.nio.ByteBuffer dst = java.nio.ByteBuffer.allocate(2048);

// Each loop iteration:
dst.clear(); // position = 0, limit = capacity
java.net.SocketAddress from = channel.receive(dst);
if (from != null) { // non-blocking mode may return null
    dst.flip();      // position = 0, limit = bytes copied
    int receivedBytes = dst.remaining();
    // Process only the receivedBytes currently in dst.
}
```

Do not forget `clear()` before the next receive: if `remaining()` is small, new datagrams are easily truncated. `flip()` prepares for reading the exact bytes just written. If the received byte count **equals** initial remaining capacity, you still cannot tell from that number alone whether the packet fit exactly or was truncated.

## 10. Common Mistakes and Fixes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Using `buffer.length` instead of `packet.getLength()` to parse | Reads extra/stale bytes | Use `getOffset()` and `getLength()` after every receive |
| Creating packet with tiny `length` despite large array | Unnecessary datagram truncation | Set limit matching valid message size |
| Reusing packet without resetting `length` | Subsequent datagram capped at previous datagram's length | Call `setLength(...)` before every subsequent receive |
| Assuming `getLength() == capacity` guarantees truncation | False errors on exact-fit packets | Treat only as a signal requiring protocol-level checks |
| Calling `receive` again to get "the rest" | Mistakenly reads the next datagram | Do not treat UDP like a continuous stream |
| Increasing `SO_RCVBUF` to fix a tiny application buffer | Still truncated when copied into packet | Separate OS queue from packet capacity |
| Decoding entire array as UTF-8 | Padding bytes and split characters corrupt data | Decode only valid slice; enforce byte-based limits |
| Holding reference to shared array in async processing | Contents overwritten on next receive | Copy valid bytes or manage buffer lifecycle |

## 11. Design Principles for Production Applications

- Define maximum UDP message size from protocol requirements before allocating buffers; bound inputs to avoid unbounded allocations. Avoid large datagrams that cause IP fragmentation and poor reliability over varying path MTUs.
- If payloads can be large or require reliable/strictly ordered delivery, consider TCP or an appropriate protocol; if staying on UDP, the application must design fragmentation, acknowledgments, timeouts, and loss/duplication/reordering handling.
- Track metrics separately for datagrams received, messages rejected for size limits, timeouts, and missing sequences (if the protocol uses sequence numbers). Do not lump all of these together as "truncation".
- Validate source address, header validity, length, and data boundaries **before** deep parsing. Remember UDP itself does not authenticate senders.
- Test with datagrams shorter than, equal to, and larger than the limit; with 0-byte datagrams; with non-zero offsets; and under repeated packet reuse.

## 12. Self-Check

**Q1.** `byte[256]` and `new DatagramPacket(buffer, 64)`: how many bytes of an 80-byte datagram are received?  
**Answer:** At most 64 bytes; the excess is discarded, even though the array is 256 bytes.

**Q2.** Buffer allows 512 bytes, `getLength() == 512`. Was it definitely truncated?  
**Answer:** No. The packet could be exactly 512 bytes or longer and truncated. Application-layer size/length conventions are needed to verify.

**Q3.** Received a 4-byte packet, then reused the same `DatagramPacket` to receive a 200-byte packet into a 1024-byte array. Which step was forgotten?  
**Answer:** Restoring `setLength(...)` before the second receive; keeping the 4-byte limit from the prior turn truncates the next packet to 4 bytes.

**Q4.** Does increasing `setReceiveBufferSize` guarantee a 10 KB datagram won't be truncated when the Java packet limit is 1 KB?  
**Answer:** No. Those are two separate buffer layers; the Java packet still holds at most 1 KB.

## Official API Documentation

- [DatagramSocket — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramSocket.html): `receive` behavior when datagram exceeds `packet.length`, timeouts, and `SO_RCVBUF`.
- [DatagramPacket — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramPacket.html): `getData`, `getOffset`, `getLength`, `setLength`, and buffer constructors.
- [DatagramChannel — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/DatagramChannel.html): `receive(ByteBuffer)` and discarding data beyond `ByteBuffer.remaining()`.