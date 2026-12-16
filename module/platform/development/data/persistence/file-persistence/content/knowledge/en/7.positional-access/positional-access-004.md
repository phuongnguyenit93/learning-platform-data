# Managing Buffer Position, Limit, and Capacity

In Java NIO, a buffer is an intermediate data container between an application and an I/O source or target. When reading a file with **FileChannel**, data is placed into a **ByteBuffer**; when writing, the application puts bytes into the buffer and transfers them to the channel. To use buffers correctly, you must understand three core properties: **position**, **limit**, and **capacity**.

These three properties define the data region that can currently be read or written. They change with each operation and form a cycle transitioning between writing data into the buffer and reading data out of the buffer. Calling operations such as **flip**, **clear**, or **compact** in the wrong order can cause the application to drop data, read unwritten memory, or overwrite data that still needs processing.

## 1. What Is a Buffer Used For?

A buffer is a memory region containing elements of the same type. In Java NIO, the **Buffer** class defines shared state; concrete subclasses such as **ByteBuffer**, **CharBuffer**, **IntBuffer**, **LongBuffer**, and **DoubleBuffer** store elements of the corresponding types.

In file persistence tasks, **ByteBuffer** is used most frequently because file data is read and written as bytes. Buffers help an application:

- Batch multiple bytes in a memory region before writing them to a file.
- Read a portion of data into RAM to parse or transform it.
- Retain partially processed data between two read calls.
- Work with **FileChannel** to read and write sequentially or at a specific position in a file.

You can visualize the data flow as follows:

~~~mermaid
flowchart LR
    A["File / FileChannel"] -->|read| B["ByteBuffer"]
    B --> C["Application parses data"]
    C --> B
    B -->|write| A
~~~

A buffer does not know whether its content represents records, JSON, images, or compressed data. The application is responsible for defining record boundaries and interpreting bytes according to the chosen format.

## 2. The Three Properties: position, limit, and capacity

Each buffer has three key state properties:

- **capacity:** the total number of elements the buffer can hold. For **ByteBuffer**, capacity is measured in bytes. This value is fixed once the buffer is created.
- **position:** the index of the next element to be read or written. Reading or writing elements usually advances position by the number of elements processed.
- **limit:** the boundary that cannot be crossed in the current mode. When writing, limit is usually equal to capacity. When reading, limit is usually the position immediately after valid data.

The three properties always satisfy the invariant:

\[
0 \leq position \leq limit \leq capacity
\]

Example of a buffer with capacity 8:

~~~text
capacity = 8
position = 3
limit = 8

Index:       0   1   2   3   4   5   6   7
             [D] [D] [D] [ ] [ ] [ ] [ ] [ ]
                          ^
                       position

Writable region: position ... limit - 1
~~~

The first three bytes have been written; position points to the next slot available for writing. The remaining slots do not yet contain valid application-generated data.

### remaining and hasRemaining

Two methods determine how much data can still be processed:

- **remaining()** returns **limit - position**.
- **hasRemaining()** returns **true** when position is less than limit.

Example:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put((byte) 10);
buffer.put((byte) 20);
buffer.put((byte) 30);

System.out.println(buffer.position());   // 3
System.out.println(buffer.limit());      // 8
System.out.println(buffer.capacity());   // 8
System.out.println(buffer.remaining());  // 5
System.out.println(buffer.hasRemaining()); // true
~~~

In write mode, remaining is the free capacity available to write. After switching to read mode with **flip**, remaining is the number of bytes left to read.

## 3. Initial State When Creating a Buffer

A **ByteBuffer** can be created using **allocate**, **allocateDirect**, or **wrap**:

~~~java
ByteBuffer heapBuffer = ByteBuffer.allocate(1024);
ByteBuffer directBuffer = ByteBuffer.allocateDirect(1024);

byte[] source = {10, 20, 30, 40};
ByteBuffer wrappedBuffer = ByteBuffer.wrap(source);
~~~

After creation:

| Creation Method | capacity | position | limit | Characteristics |
|---|---:|---:|---:|---|
| **allocate(1024)** | 1024 | 0 | 1024 | Heap memory managed by the JVM |
| **allocateDirect(1024)** | 1024 | 0 | 1024 | Direct memory, typically off-heap |
| **wrap(array)** | **array.length** | 0 | **array.length** | Buffer shares the passed-in byte array |

**allocate** fits most standard cases. **allocateDirect** can be useful for large, repeated I/O operations because the provider may transfer data more efficiently between the buffer and the OS. However, direct buffers have higher allocation and management costs; never assume they are always faster. Measure performance with a realistic workload.

**wrap(array)** does not copy the array. Modifying bytes through the buffer modifies the original array and vice versa. A wrapped buffer has capacity equal to the array length, position equal to 0, and limit equal to the array length.

## 4. Switching Between Write Mode and Read Mode

A buffer typically follows this lifecycle:

1. Prepare memory to write.
2. Put data into the buffer.
3. Switch the buffer to read mode.
4. Read or process the valid data region.
5. Prepare the buffer again for further writes.

The three essential operations to know are **flip**, **clear**, and **rewind**.

### flip(): Switching from Writing to Reading

As data is written into the buffer, position advances. Once writing finishes, position sits right after the last byte. Call **flip()** to set limit to the current position and reset position to 0:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put((byte) 10);
buffer.put((byte) 20);
buffer.put((byte) 30);

System.out.println(buffer.position()); // 3
System.out.println(buffer.limit());    // 8

buffer.flip();

System.out.println(buffer.position()); // 0
System.out.println(buffer.limit());    // 3
System.out.println(buffer.remaining()); // 3
~~~

After flip:

~~~text
capacity = 8
position = 0
limit = 3

Index:       0   1   2   3   4   5   6   7
             [10][20][30]|   [ ] [ ] [ ] [ ]
              ^
           position       ^
                           limit
~~~

The buffer now allows reading only the three written bytes. The remaining space is outside the valid data region for this read pass.

Calling **flip()** a second time without writing new data can set limit to 0 because position is currently 0. This is a common bug that causes read loops to process zero bytes.

### clear(): Preparing to Rewrite the Entire Buffer

Once data has been processed and you want to reuse the buffer, call **clear()**:

~~~java
buffer.clear();

System.out.println(buffer.position()); // 0
System.out.println(buffer.limit());    // 8
System.out.println(buffer.capacity()); // 8
~~~

**clear()** sets position to 0 and limit to capacity. It does not erase or zero out the bytes in memory; it only updates state so the application can overwrite the entire buffer. Old data may still sit in memory, but is not considered valid data for the new pass.

### rewind(): Re-reading Existing Data

If you want to read again from the beginning without changing the limit boundary, use **rewind()**:

~~~java
buffer.flip(); // position = 0, limit = valid byte count

// Read part of the data.
byte first = buffer.get();

// Reset position to 0 to read again.
buffer.rewind();

byte firstAgain = buffer.get();
~~~

**rewind()** preserves limit and resets position to 0. It is appropriate when you need to traverse the same data region again. Unlike **clear()**, it does not reset limit to capacity.

Quick comparison:

| Operation | position After | limit After | Purpose |
|---|---:|---:|---|
| **flip()** | 0 | old position | Switch to reading what was just written |
| **clear()** | 0 | capacity | Prepare to overwrite the entire buffer |
| **rewind()** | 0 | Unchanged | Re-read the current data region |

## 5. compact(): Keeping Unprocessed Bytes for Further Writing

In stream processing, a buffer may contain multiple records while the current pass only processes complete ones. Trailing bytes might not yet be enough to form a full record. Calling **clear()** would discard the remaining bytes from the buffer's state.

**compact()** solves this: it copies remaining elements from position to limit to the beginning of the buffer, places position right after the retained portion, and sets limit to capacity.

Example:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put(new byte[] {10, 20, 30, 40, 50});
buffer.flip();

// First two bytes processed.
buffer.get();
buffer.get();

// Retain the three unprocessed bytes.
buffer.compact();

System.out.println(buffer.position()); // 3
System.out.println(buffer.limit());    // 8
System.out.println(buffer.capacity()); // 8
~~~

State before compact:

~~~text
capacity = 8, position = 2, limit = 5

Index:       0   1   2   3   4   5   6   7
             [10][20][30][40][50]|[ ] [ ] [ ]
                          ^           ^
                       position      limit
~~~

State after compact:

~~~text
capacity = 8, position = 3, limit = 8

Index:       0   1   2   3   4   5   6   7
             [30][40][50][ ] [ ] [ ] [ ] [ ]
                          ^
                       position
~~~

The three unprocessed bytes are kept at the front of the buffer. The application can read more bytes into the free space and then call flip to continue processing.

### When to Use compact Instead of clear?

- Use **clear()** when all data in the buffer has been processed or can be discarded.
- Use **compact()** when unprocessed data must be preserved and new data will be appended after it.

This pattern is common when data arrives in chunks whose boundaries do not align with record boundaries.

## 6. Relative and Absolute Element Reads and Writes

ByteBuffer offers two groups of operations:

- **Relative operation:** operates at the current position and automatically advances position.
- **Absolute operation:** operates at a specified index without changing position.

Example:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put((byte) 11);        // Writes at position 0, position becomes 1
buffer.put((byte) 22);        // Writes at position 1, position becomes 2

buffer.put(5, (byte) 99);     // Writes directly at index 5, position stays 2

byte first = buffer.get();    // Reads at position 2, position becomes 3
byte valueAtFive = buffer.get(5); // Reads index 5, position stays 3
~~~

Note: absolute operations must still fall within limit, not merely within capacity. If the index is outside the valid range, the buffer can throw **IndexOutOfBoundsException**.

| Method | Uses Current position? | Advances position? |
|---|---|---|
| **get()** | Yes | Yes |
| **get(byte[])** | Yes | Yes |
| **get(index)** | No | No |
| **put(byte)** | Yes | Yes |
| **put(byte[])** | Yes | Yes |
| **put(index, byte)** | No | No |

Absolute operations are helpful when a record structure has fields at fixed offsets. For instance, an application can read the header first, check the version at a specific byte, and then decide how to parse the payload.

Do not use absolute get/put to bypass limit. Limit defines the valid data boundary in the current state; capacity only represents the allocated memory size.

## 7. mark and reset: Bookmarking a Position to Return To

Buffers also support **mark()** and **reset()**:

- **mark()** saves the current position.
- **reset()** restores position back to the saved mark.
- If the buffer changes limit in a way that invalidates the mark, or if clear/flip/rewind/compact is called, the mark may be discarded.

Example:

~~~java
ByteBuffer buffer = ByteBuffer.wrap(
    new byte[] {10, 20, 30, 40}
);

buffer.get(); // position = 1
buffer.mark(); // Mark position = 1

buffer.get(); // position = 2
buffer.get(); // position = 3

buffer.reset(); // Return to position = 1
byte value = buffer.get(); // Reads 20 again
~~~

Mark is useful when parsing a multi-field header and needing to return to the start of a section. However, for complex parsers, design explicit state and offsets to avoid relying on a mark that gets invalidated when the buffer switches modes.

## 8. Combining ByteBuffer with FileChannel for File Reading

**FileChannel.read(ByteBuffer)** reads bytes from the channel into the buffer. Each read byte advances the buffer's position. After reading, the buffer is in write mode because position points immediately after the newly received data. Call **flip()** before reading those bytes from the buffer.

Example of reading a file in blocks:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "records.bin");
ByteBuffer buffer = ByteBuffer.allocate(4096);

try (FileChannel channel = FileChannel.open(
        file,
        StandardOpenOption.READ)) {

    int bytesRead;
    while ((bytesRead = channel.read(buffer)) != -1) {
        if (bytesRead == 0) {
            continue;
        }

        buffer.flip();

        while (buffer.hasRemaining()) {
            byte value = buffer.get();
            processByte(value);
        }

        buffer.clear();
    }
} catch (IOException e) {
    throw new IllegalStateException("Unable to read file", e);
}
~~~

In this example:

1. The buffer starts at position 0 and limit equal to capacity.
2. FileChannel writes bytes into the buffer, advancing position.
3. flip sets position to 0 and limit to the number of bytes just read.
4. The loop processes bytes in the valid region.
5. clear prepares the buffer for the next read.

**processByte** represents data-processing logic. If an application parses multi-byte records, do not process bytes independently; use a stateful parser and retain partial records using **compact()**.

### Do Not Assume a Single read Fills the Buffer

A single **channel.read(buffer)** call may read fewer bytes than capacity. The return value is the actual number of bytes read or **-1** on EOF. Therefore, only process the region from 0 to the number of bytes read after flip.

When working with non-blocking channels, read may return 0 if no data is currently available. Do not treat 0 as EOF. With a normal FileChannel, I/O is blocking; the loop should still handle return values according to the API contract.

## 9. Retaining Incomplete Records with compact

Suppose a file format uses fixed 4-byte records. One read might stop after 6 bytes: the application processes the first record, while the first 2 bytes of the next record must be kept to combine with the next read.

Handling pattern:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);

while (true) {
    int count = channel.read(buffer);

    if (count == -1) {
        break;
    }

    buffer.flip();

    while (buffer.remaining() >= Integer.BYTES) {
        int record = buffer.getInt();
        processRecord(record);
    }

    // Move the remaining bytes (fewer than 4) to the start of the buffer.
    buffer.compact();
}

// At EOF, any remaining data must be checked.
// If the format requires 4-byte records, leftover bytes indicate a truncated record.
if (buffer.position() != 0) {
    throw new IOException("File ended mid-record");
}
~~~

After calling compact, position equals the number of retained bytes. The next read writes new data after these bytes. Once flipped again, the parser sees both the incomplete old portion and the new data.

In a real-world application, handle the case where the buffer is full yet the parser cannot consume any bytes. Then the record may exceed capacity or a header may declare an invalid size. Validate record length before waiting for more data to avoid a non-progressing loop or excessive memory allocation.

## 10. Writing Data Through FileChannel and Handling Partial Writes

When writing, the application puts bytes into the buffer, calls flip, and writes the buffer to FileChannel. **FileChannel.write(buffer)** can write fewer bytes than remaining. Therefore, loop until **hasRemaining()** returns false to write the entire buffer.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "message.bin");
byte[] bytes = "Persistent data".getBytes(StandardCharsets.UTF_8);

try (FileChannel channel = FileChannel.open(
        file,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE)) {

    ByteBuffer buffer = ByteBuffer.allocate(bytes.length);
    buffer.put(bytes);
    buffer.flip();

    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
} catch (IOException e) {
    throw new IllegalStateException("Unable to write data", e);
}
~~~

After each write, the buffer's position advances by the number of bytes written. If write only writes part of the data, the next iteration continues from the current position. Once the buffer is exhausted, position equals limit.

To reuse the buffer for writing the next chunk:

~~~java
buffer.clear();
buffer.put(nextChunk);
buffer.flip();

while (buffer.hasRemaining()) {
    channel.write(buffer);
}
~~~

Do not call clear before old data has been completely written; clear discards the state of the remaining data waiting to be written.

## 11. Distinguishing FileChannel Position from ByteBuffer Position

There are two distinct positions when using FileChannel:

- **FileChannel.position():** current offset in the file, in bytes.
- **ByteBuffer.position():** next index in the buffer memory to be read or written.

These two values often advance together during sequential I/O, but are not the same concept.

| Operation | Channel Position | Buffer Position |
|---|---|---|
| **channel.read(buffer)** | Advances by bytes read | Advances by bytes received |
| **channel.write(buffer)** | Advances by bytes written | Advances by bytes sent |
| **channel.read(buffer, fileOffset)** | Channel's current position unchanged | Advances by bytes read |
| **channel.write(buffer, fileOffset)** | Channel's current position unchanged | Advances by bytes written |
| **buffer.flip()** | Unchanged | Set to 0 and limit set to old position |
| **buffer.clear()** | Unchanged | Set to 0 and limit set to capacity |

### Reading at a Specific Offset

FileChannel has an overload to read at a given position:

~~~java
ByteBuffer header = ByteBuffer.allocate(16);

int count = channel.read(header, 0L);

if (count == -1) {
    throw new IOException("File has no header");
}

header.flip();
~~~

The second parameter is the byte position in the file. This operation does not change FileChannel's current position, yet still advances **header**'s position by the number of bytes received. If the header needs all 16 bytes, loop reading until complete or EOF; a single read does not guarantee receiving everything.

Positional reading is useful when multiple threads access independent regions of the same file or when a format places header, index, and payload at known offsets. If multiple threads share one ByteBuffer, they can still contend on the buffer's position; use separate buffers or appropriate state copies.

## 12. Common Mistakes When Managing Buffer State

| Mistake | Consequence | Fix |
|---|---|---|
| Forgetting flip after writing | Limit stays equal to capacity; may read unwritten region | Call flip before reading newly written data |
| Calling flip twice | Limit can become 0 | Only flip when the buffer is in write mode |
| Calling clear while unprocessed data remains | Remaining data is lost from state | Use compact if data must be kept |
| Calling compact when not in read mode | Copies the wrong region or keeps unwanted data | Switch to read mode first |
| Assuming read/write processes the whole buffer | Drops bytes on partial channel operations | Loop with hasRemaining or check byte counts |
| Confusing buffer position with file position | Reads or writes at wrong offset | Track both states separately |
| Using capacity instead of remaining | May read outside valid data | Use limit and remaining |
| Thinking clear erases bytes | Old data remains in memory | Treat clear as a state reset, not content erasure |

Exceptions you may encounter:

- **BufferUnderflowException:** reading more elements than remaining.
- **BufferOverflowException:** writing more elements than remaining.
- **InvalidMarkException:** calling reset when the mark is no longer valid.
- **ReadOnlyBufferException:** attempting to write into a read-only buffer.

When encountering these errors, inspect the state cycle before arbitrarily increasing capacity or adding conditions. Most bugs stem from misusing position or limit.

## 13. Testing State Transitions

Buffers can be tested without creating files. The following example verifies flip, read, and compact:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.ByteBuffer;

import org.junit.jupiter.api.Test;

class ByteBufferStateTest {
    @Test
    void flipAndCompactPreserveUnreadBytes() {
        ByteBuffer buffer = ByteBuffer.allocate(8);

        buffer.put(new byte[] {10, 20, 30, 40, 50});
        assertEquals(5, buffer.position());
        assertEquals(8, buffer.limit());

        buffer.flip();
        assertEquals(0, buffer.position());
        assertEquals(5, buffer.limit());

        assertEquals(10, buffer.get());
        assertEquals(20, buffer.get());

        buffer.compact();
        assertEquals(3, buffer.position());
        assertEquals(8, buffer.limit());

        buffer.put((byte) 60);
        buffer.flip();

        assertEquals(30, buffer.get());
        assertEquals(40, buffer.get());
        assertEquals(50, buffer.get());
        assertEquals(60, buffer.get());
        assertEquals(0, buffer.remaining());
    }
}
~~~

The test verifies that three unread bytes are compacted to the start of the buffer, a new byte is appended, and all four bytes are read in the right order.

Additional tests should cover:

- Empty buffer, exact-full buffer, and partially filled buffer.
- Calling flip, clear, and rewind in the proper cycle.
- Relative get/put advancing position; absolute get/put leaving position unchanged.
- Channel reading EOF and channel filling only part of the buffer.
- Channel write writing partially and the loop continuing until the buffer empties.
- Truncated record at EOF and records larger than capacity.

## 14. Principles to Remember

- Capacity is the fixed container size; position is the next index; limit is the current read or write boundary.
- Always maintain the invariant **0 ≤ position ≤ limit ≤ capacity**.
- Write into the buffer, then call **flip()** before reading.
- Call **clear()** once old data has been processed; clear does not erase bytes.
- Use **rewind()** to re-read the current data region.
- Use **compact()** to retain unprocessed bytes and continue receiving data.
- Relative get/put changes position; absolute get/put uses a separate index and does not change position.
- FileChannel position and ByteBuffer position are independent states.
- Channel reads and writes may be partial; check results and loop while data remains.
- Test state transitions and scenarios where data splits across multiple reads.

## Self-Check Exercises

1. A ByteBuffer has capacity 16, position 7, and limit 12. How many bytes remain to be read or written?
2. After writing 5 bytes into a new buffer, why is it necessary to call flip before reading?
3. What are the differences between clear, rewind, and flip?
4. When a parser has only processed part of the data, why is compact more suitable than clear?
5. How do relative get and absolute get differ regarding position?
6. Which positions does FileChannel.read(buffer, offset) change? Why must it be distinguished from channel.read(buffer)?
7. Why does a FileChannel write loop need to check buffer.hasRemaining()?
8. If 2 bytes remain at the end of a file while each record requires 4 bytes, how should the application handle it?
9. Does capacity increase when buffer position increases? Why or why not?

When processing file data in blocks, treat position, limit, and capacity as a state contract. Every transition between writing, reading, and retaining data requires the matching operation; by doing so, an application can process large files incrementally without dropping or misreading bytes.
