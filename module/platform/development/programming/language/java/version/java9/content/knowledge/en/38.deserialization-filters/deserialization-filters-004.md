# Limiting Total Bytes via `ObjectInputFilter.FilterInfo`

`ObjectInputFilter` was introduced in Java 9 to control data when `ObjectInputStream` deserializes objects. `ObjectInputFilter.FilterInfo` provides information about the object being read and the stream state, where `streamBytes()` returns the number of bytes consumed from the stream at the time the filter is invoked.

With `streamBytes()`, a filter can reject an object graph when the number of bytes read exceeds an allowed budget. However, this is a counter at filter invocation points during deserialization, not a raw byte limiter wrapping every read operation. If you need an absolute guarantee that no more than N bytes are read from a source, combine the filter with a byte-bounded input stream.

## 1. `ObjectInputFilter` and `FilterInfo`

`ObjectInputFilter` is the callback that `ObjectInputStream` uses to decide whether an object or array is permitted to be deserialized. A filter can be installed for an individual stream via `ObjectInputStream.setObjectInputFilter(...)`, or configured at the JVM level per deployment policy.

`FilterInfo` provides five main pieces of information:

| Method | Meaning |
| --- | --- |
| `serialClass()` | The class of the object or array being checked; may be `null` on certain callbacks, such as callbacks related to already-read references. |
| `arrayLength()` | The number of elements in the array being checked; returns `-1` if the callback is not for an array. |
| `depth()` | Current depth of the object graph being deserialized. |
| `references()` | Number of object references read in the stream up to that point. |
| `streamBytes()` | Total number of bytes consumed from the stream up to the time the filter is invoked. |

`streamBytes()` is a cumulative count from the start of the stream, including serialization data read prior to the current callback. It is not the file size, not the size of the current object, and does not predict remaining bytes.

## 2. Reading `streamBytes()` to Set a Byte Budget

Simple filter example:

```java
private static final long MAX_STREAM_BYTES = 1_048_576;

ObjectInputFilter byteLimitFilter = info -> {
    if (info.streamBytes() > MAX_STREAM_BYTES) {
        return ObjectInputFilter.Status.REJECTED;
    }
    return ObjectInputFilter.Status.UNDECIDED;
};
```

When the number of bytes read exceeds 1 MiB, the filter returns `REJECTED`. `ObjectInputStream` will reject deserialization and typically throws `InvalidClassException` indicating that the filter rejected it.

Use the `>` comparison if a stream matching the budget exactly is allowed. If policy requires rejecting as soon as the threshold is reached, clearly define the business threshold and use the corresponding comparison; remember that the value is only observed at callbacks.

### Meaning of the Three Statuses

- `ALLOWED`: the filter allows the target at the current callback.
- `REJECTED`: rejects the target; deserialization is aborted.
- `UNDECIDED`: the filter has not made a decision. This status is appropriate when the byte count and other limits are still within thresholds, giving other filter rules a chance to decide.

In a filter combining multiple conditions, return `REJECTED` immediately when any limit is violated and return `UNDECIDED` when the current callback has no reason to reject.

## 3. Installing the Filter Before Reading Objects

Install the filter on `ObjectInputStream` before the first `readObject()` call:

```java
try (ObjectInputStream input = new ObjectInputStream(source)) {
    input.setObjectInputFilter(byteLimitFilter);
    Object value = input.readObject();
}
```

Set the filter early so the very first objects are also subject to the inspection policy. Do not wait until part of the data has been read before installing the filter.

A stream-specific filter applies only to that stream. For applications receiving serialization data from multiple sources, ensure every `ObjectInputStream` is configured with an appropriate policy; do not assume that installing a filter on one stream automatically protects other streams.

## 4. Combining Byte Limits With Other Properties

Do not limit bytes alone. An object graph that is small in bytes can still be too deep, have too many references, or request a huge array allocation. A filter can check multiple properties simultaneously:

```java
private static final long MAX_BYTES = 1_048_576;
private static final long MAX_DEPTH = 32;
private static final long MAX_REFERENCES = 10_000;
private static final long MAX_ARRAY_LENGTH = 65_536;

ObjectInputFilter filter = info -> {
    if (info.streamBytes() > MAX_BYTES
            || info.depth() > MAX_DEPTH
            || info.references() > MAX_REFERENCES
            || info.arrayLength() > MAX_ARRAY_LENGTH) {
        return ObjectInputFilter.Status.REJECTED;
    }

    Class<?> type = info.serialClass();
    if (type != null && !isAllowedType(type)) {
        return ObjectInputFilter.Status.REJECTED;
    }

    return ObjectInputFilter.Status.UNDECIDED;
};
```

`arrayLength()` is `-1` when a callback is unrelated to an array, so the condition `arrayLength() > MAX_ARRAY_LENGTH` does not mistakenly reject ordinary callbacks. `serialClass()` also requires a null check before comparing or reading the class name.

`isAllowedType` in the snippet above represents an application-defined allowlist policy. In a real application, list the exact DTOs and required data types rather than allowing every class on the classpath.

## 5. Built-In Filter Pattern With `maxbytes`

Java provides filter patterns to declare common limits without writing the entire callback manually:

```java
ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
    "maxbytes=1048576;maxdepth=32;maxrefs=10000;maxarray=65536");
```

Useful properties:

| Property | Limit |
| --- | --- |
| `maxbytes` | Stream bytes consumed at filter checkpoints. |
| `maxdepth` | Object graph depth. |
| `maxrefs` | Number of object references. |
| `maxarray` | Array length. |

Filter patterns can be combined with class/package name patterns to restrict allowed types. When dynamic policies or logging of rejection reasons are needed, a custom filter using `FilterInfo` is more flexible.

`maxbytes` remains a limit belonging to the serialization filter mechanism. It is evaluated when the filter is invoked; it does not replace byte limits at the `InputStream` layer reading from a socket, file, or underlying data source.

## 6. Important Limitation: Filters Do Not Run for Every Byte

Do not interpret `streamBytes()` as a counter checked after every single byte read. The filter is invoked at checkpoints during object/array and reference deserialization; primitive bytes or payload contents may be read between two callbacks.

For example, when deserializing an object with a large `byte[]` field:

1. The filter may be invoked to check the enclosing object.
2. The filter is invoked to check the array and learns `arrayLength()`.
3. The byte contents of the array are read into memory after the array check callback.
4. If the stream has no subsequent object, there may not be another callback to observe the increased byte count after the payload is read.

Therefore, a single object with a large payload can exceed the byte budget between two checkpoints. The next callback may observe that `streamBytes()` has exceeded the threshold and reject the next object, while the earlier large object has already finished reading.

This is why you must distinguish a **limit at deserialization checkpoints** from a **hard limit on bytes read from the source**.

## 7. Using a Bounded Input Stream for a Hard Byte Limit

If the requirement is to prevent `ObjectInputStream` from receiving more than N bytes from the source, place a bounded wrapper beneath it:

```text
File / socket / input source
          |
          v
LimitedInputStream (max N bytes)
          |
          v
ObjectInputStream
          |
          v
ObjectInputFilter (type, depth, refs, streamBytes, arrayLength)
```

The wrapper must bound `read()`, `read(byte[], off, len)`, and `skip()`. If only one read method is overridden, another read path can bypass the counter. If `mark/reset` is supported, the counter must be restored properly upon reset; the example below deliberately disables `mark/reset` to avoid corrupting the budget.

Once the wrapper has supplied N bytes and the object still needs more data, it returns EOF. `ObjectInputStream` will report that the stream ended prematurely, typically with `EOFException`. No bytes beyond the budget are passed up to the deserialization layer.

## 8. Complete Java 17 Program

The following example creates a stream containing two objects. The first object holds a 1,024-byte array; the second object is smaller. The custom filter has a 128-byte threshold. Because the array-checking callback occurs before the array payload is read, the large first object can complete; the subsequent callback observes that total bytes have exceeded the threshold and rejects the second object. The same data is then read again through `LimitedInputStream` to demonstrate a hard limit.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InvalidClassException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;
import java.util.Objects;

public class Main {
    private static final long FILTER_BYTE_LIMIT = 128;
    private static final long HARD_BYTE_LIMIT = 128;

    static final class Payload implements Serializable {
        private static final long serialVersionUID = 1L;
        final byte[] data;

        Payload(int size) {
            data = new byte[size];
        }
    }

    static final class LimitedInputStream extends FilterInputStream {
        private long remaining;

        LimitedInputStream(InputStream input, long limit) {
            super(input);
            if (limit < 0) {
                throw new IllegalArgumentException("limit must be non-negative");
            }
            remaining = limit;
        }

        @Override
        public int read() throws IOException {
            if (remaining == 0) {
                return -1;
            }
            int value = super.read();
            if (value != -1) {
                remaining--;
            }
            return value;
        }

        @Override
        public int read(byte[] buffer, int offset, int length) throws IOException {
            Objects.requireNonNull(buffer);
            Objects.checkFromIndexSize(offset, length, buffer.length);
            if (length == 0) {
                return 0;
            }
            if (remaining == 0) {
                return -1;
            }
            int allowed = (int) Math.min((long) length, remaining);
            int count = super.read(buffer, offset, allowed);
            if (count > 0) {
                remaining -= count;
            }
            return count;
        }

        @Override
        public long skip(long count) throws IOException {
            if (count <= 0 || remaining == 0) {
                return 0;
            }
            long skipped = super.skip(Math.min(count, remaining));
            remaining -= skipped;
            return skipped;
        }

        @Override
        public int available() throws IOException {
            return (int) Math.min((long) super.available(), remaining);
        }

        @Override
        public boolean markSupported() {
            return false;
        }

        @Override
        public synchronized void mark(int readLimit) {
        }

        @Override
        public synchronized void reset() throws IOException {
            throw new IOException("mark/reset is not supported");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] serialized = serializePayloads();
        System.out.println("serialized stream bytes: " + serialized.length);

        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(serialized))) {
            input.setObjectInputFilter(info -> {
                if (info.streamBytes() > FILTER_BYTE_LIMIT
                        || info.depth() > 16
                        || info.references() > 1000
                        || info.arrayLength() > 4096) {
                    return ObjectInputFilter.Status.REJECTED;
                }

                Class<?> type = info.serialClass();
                if (type != null && type != Payload.class && type != byte[].class) {
                    return ObjectInputFilter.Status.REJECTED;
                }
                return ObjectInputFilter.Status.UNDECIDED;
            });

            input.readObject();
            System.out.println("large first object passed its filter checkpoints");

            try {
                input.readObject();
                throw new AssertionError("second object should be rejected");
            } catch (InvalidClassException expected) {
                System.out.println("next object rejected after byte budget: "
                    + expected.getMessage().contains("filter status: REJECTED"));
            }
        }

        try (ObjectInputStream input = new ObjectInputStream(
                new LimitedInputStream(
                    new ByteArrayInputStream(serialized), HARD_BYTE_LIMIT))) {
            input.readObject();
            throw new AssertionError("hard byte limit should stop the large object");
        } catch (EOFException expected) {
            System.out.println("hard input limit stopped reading at "
                + HARD_BYTE_LIMIT + " bytes");
        }
    }

    private static byte[] serializePayloads() throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ObjectOutputStream output = new ObjectOutputStream(bytes)) {
            output.writeObject(new Payload(1024));
            output.writeObject(new Payload(16));
        }
        return bytes.toByteArray();
    }
}
```

Save as `Main.java`, compile, and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Exact stdout:

```text
serialized stream bytes: 1124
large first object passed its filter checkpoints
next object rejected after byte budget: true
hard input limit stopped reading at 128 bytes
```

In the example, `FILTER_BYTE_LIMIT` illustrates rejection at a filter callback. `HARD_BYTE_LIMIT` caps the number of bytes the wrapper passes to `ObjectInputStream`, including the serialization stream header. `LimitedInputStream` returns EOF once the budget is exhausted; if an object is incomplete, reading fails.

## 9. Choosing Appropriate Limits for Your Application

Byte limits should derive from the data contract and real workloads:

- **Small messages:** set the budget based on the maximum valid payload size, plus serialization overhead with headroom.
- **Large object graphs:** combine a byte budget with depth, references, and array length to restrict CPU/memory-intensive structures.
- **File uploads:** check file size early if the source is a file of known size, yet still place a limit on the input stream to control the actual bytes read.
- **Sockets or HTTP bodies:** enforce limits at the stream layer while reading data; do not rely solely on `Content-Length` or sender-supplied metadata.
- **Multiple objects in one stream:** remember that `streamBytes()` is a cumulative counter for the entire stream and does not reset after each `readObject()`.

Do not choose a threshold so low that valid data is rejected, nor so high that protective value is lost. Monitor actual payload sizes and tune policies based on metrics.

## 10. What `streamBytes()` Does Not Replace

`streamBytes()` does not replace other defensive layers:

1. **Type allowlist:** a byte limit does not stop unwanted classes from being deserialized if the filter does not check `serialClass()`.
2. **Array limits:** a single large array can cause memory pressure; check `arrayLength()` separately.
3. **Depth/reference limits:** deep or heavily referenced object graphs require dedicated limits.
4. **Raw byte limit:** use a bounded input stream so no more than N bytes are transferred from the source.
5. **Business validation:** after deserialization, you still must validate application data, state, and permissions.
6. **Sender authentication:** the filter does not verify identity, signatures, or data integrity.

A serialization filter is a defensive layer when reading object graphs; it does not turn serialization data from untrusted sources into trusted data.

## 11. Common Mistakes

1. **Confusing `streamBytes()` with file size.** This is the number of bytes consumed at the time of the callback, not the total input length.
2. **Assuming the filter is invoked after every byte.** The filter runs at object/array deserialization checkpoints; primitive payloads may be read between callbacks.
3. **Checking only the first object.** For streams containing multiple objects, understand the cumulative counter and the policy applied across the whole stream.
4. **Using `arrayLength()` instead of `streamBytes()`.** One field is the array element count, while the other is the number of bytes read.
5. **Failing to handle a null `serialClass()`.** Callbacks do not always carry a specific class; always check for null before use.
6. **Returning `ALLOWED` too early.** Doing so can deprive other filters of the chance to decide; use `UNDECIDED` when the current filter has not rejected.
7. **Limiting only bytes while omitting depth/references/arrays.** Other resource dimensions can still cause heavy load.
8. **Installing the filter after `readObject()`.** The first object has already been read before the policy is set.
9. **Relying solely on the filter to bound socket/file bodies.** Place a bounded input stream beneath `ObjectInputStream` when a cap on actual bytes read is required.
10. **Wrapper overriding only `read()`.** `ObjectInputStream` can read into arrays or skip; every read path must be bounded.
11. **Allowing mark/reset without restoring the counter.** A reset can corrupt the counter; the limiting example disables mark/reset.
12. **Relying on `System.gc()` or the filter for resource management.** Those are unrelated to limiting input bytes.

## 12. Key Takeaways

1. `FilterInfo.streamBytes()` returns the number of bytes consumed from the stream at the time the filter is invoked.
2. `streamBytes()` is a cumulative counter, not the final size of a file or object.
3. Returning `REJECTED` when exceeding the budget causes `ObjectInputStream` to reject the object, typically with `InvalidClassException`.
4. Byte limits can be combined with `depth()`, `references()`, `arrayLength()`, and an allowlist via `serialClass()`.
5. Filter patterns support `maxbytes`, `maxdepth`, `maxrefs`, and `maxarray`.
6. Filters do not run for every byte; large payloads may be read between two checkpoints.
7. When a hard limit on source-supplied bytes is needed, place a bounded input stream beneath `ObjectInputStream`.
8. Install the filter before the first object read and apply policies to every stream receiving serialization data.