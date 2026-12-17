# Reading, Writing, and Position State in a Data Stream

Programs frequently exchange data with files, memory, devices, pipes, sockets, or other components. Instead of having to know every detail of each source and destination, a runtime can provide a common interface called a **stream**. The reading side consumes data from the stream; the writing side sends data into the stream. With certain streams, a program can also move to another position, re-read data, or overwrite an existing region.

To use a stream correctly, you must understand its state: whether the stream is open or closed, whether reading or writing is permitted, where the current position is, whether the end of data has been reached, whether the latest operation failed, and which buffer currently holds the data. A single read may return less data than requested; a single write may accept only part of the data; and the stream's logical position does not necessarily match the number of bytes read from the underlying device.

Within the **RUNTIME_FUNDAMENTALS** module, this material explains the runtime of programs and software in general, independent of any specific programming language. Streams can be provided by a runtime, library, operating system, device, or protocol. Specific rules depend on the stream type and API contract, but the principles of reading, writing, position, and state apply broadly.

## 1. What Is a Stream?

### 1.1. An Interface for Data Sources and Destinations

A **stream** is an abstraction representing a flow of data read from a source or written to a destination. Sources/destinations can be:

- A file on a storage device.
- A pipe connecting one component's output to another component's input.
- A socket connected over a network.
- A hardware device or I/O interface.
- A memory region or buffer within a process.
- Another stream wrapped by compression, encryption, or format-conversion layers.

~~~text
Data source ──► Input stream ──► Program

Program ──► Output stream ──► Data destination
~~~

Streams decouple how a program consumes or produces data from source/destination specifics. However, not all streams share the same capabilities. Regular files typically support seeking; pipes or sockets usually allow only forward sequential reads/writes and do not support moving back to earlier positions.

### 1.2. Streams and Buffers

A stream often uses one or more buffers to reduce calls to underlying layers:

~~~text
Source / device
      │
      ▼
Runtime or library buffer
      │
      ▼
Program reads data

Program writes data
      │
      ▼
Runtime or library buffer
      │
      ▼
Operating system / device / destination
~~~

Buffers coalesce many small operations into larger ones, reducing I/O overhead. In return, data written by a program into a buffer may not yet have reached the destination; data just read may already have been prefetched from the source even though the program has only consumed part of it.

### 1.3. A Stream Is Not Necessarily a File

The term "file stream" sometimes leads learners to assume every stream has a position and size like a file. In reality:

| Stream Type | Common Characteristics |
|---|---|
| Regular file | Can usually read/write by position, seek, and query size if supported by the source |
| Pipe | Data flows in one direction, typically non-seekable |
| Socket | Data arrives over the network, may arrive across multiple reads, and lacks built-in message boundaries like some application protocols |
| Device | Behavior depends on driver and device; may have custom read/write rules |
| Memory stream | Data resides in an in-memory buffer, usually supports positional access |
| Transform stream | Transforms data while reading/writing, e.g., decompression or decryption; position may not map directly to source bytes |

## 2. Stream Directions and Modes

### 2.1. Input Streams and Output Streams

- An **input stream** supplies data for a program to read.
- An **output stream** accepts data written by a program.

Some objects support both reading and writing (*duplex* or *bidirectional streams*). However, read and write capabilities can have separate positions, separate buffers, and specific mode-switching rules.

### 2.2. Open Modes

When opening a stream, a program typically chooses an access mode:

- Read-only.
- Write-only.
- Read and write.
- Create new or overwrite existing data.
- Append to the end of existing data (*append*).
- Binary access or text processing.

The open mode dictates which operations are valid and how the stream initializes its position. For example, append mode typically directs writes to the end of the data per the API contract; never assume a prior seek changes the write target if append mode enforces its own rules.

### 2.3. Open and Closed States

A stream normally starts in an open state after being created or opened successfully. When closed:

- No further reads/writes may occur through the closed handle.
- Write buffers may be flushed according to close rules.
- Underlying resources may be released.
- Pending operations may be cancelled or fail depending on stream type.

Closing a stream wrapper does not always close the underlying resource. Some APIs distinguish ownership of the stream from ownership of the underlying handle. Knowing who is responsible for closing prevents double-closing or dropping a resource still used elsewhere.

## 3. Current Position (Stream Position)

### 3.1. What Does Position Represent?

For streams supporting positioning, **position** represents the point where the next read or write operation will start according to the stream's rules. For a simple binary file, position is usually measured as a byte offset from the start of the file.

~~~text
File:
Offset  0       4       8       12      16
        │       │       │       │       │
        ▼       ▼       ▼       ▼       ▼
        [ A ][ B ][ C ][ D ][ E ][ F ][ G ]
                        ▲
                  Position = 12

The next read starts at offset 12.
~~~

Reading 4 bytes from position 12 typically advances the logical position to 16. Writing 3 bytes at position 12 typically advances it to 15. Actual behavior depends on stream type, text mode, and API.

### 3.2. Logical Position vs. Physical Position

With buffered streams, a program may have prefetched a large block from the operating system into a buffer. The underlying cursor may already be ahead of the position consumed by the program.

~~~text
File / source
    │ prefetches a block
    ▼
Buffer: [already consumed][waiting to be read]
          ▲
          Program's logical position

The underlying handle may already have read up to the end of the buffer.
~~~

Therefore, distinguish among:

- **Logical stream position:** the position reported to the program by the stream API per contract.
- **Underlying source position:** the position of the underlying handle or source, which may have advanced ahead due to buffering.
- **Buffer cursor:** the read/write index inside the current buffer.

Do not adjust the underlying handle directly while still using a buffered stream unless the API permits coordination; the two layers can fall out of sync.

### 3.3. Read Position and Write Position

A bidirectional stream may use a shared position or two independent positions:

~~~text
Bidirectional stream
  Read position  ──► next read point
  Write position ──► next write point
~~~

There is no single rule across all APIs. Some file interfaces share a file position; some abstractions separate read/write cursors; duplex sockets have independent send and receive streams. Check the contract of the stream type in use.

### 3.4. Position Is Not Necessarily a Character Count

In binary streams, offsets are usually measured in bytes. In text streams, position can involve character encoding, multi-byte characters, newline transformations, or decoder buffers.

For instance, a single Unicode character can be encoded across multiple bytes. Therefore:

- The number of characters read does not necessarily equal the number of bytes consumed.
- A byte offset is not necessarily a valid character boundary.
- Some text APIs use opaque position tokens rather than arbitrary byte offsets.

## 4. Reading Data (`read`)

### 4.1. How Much Does a Read Request at Most?

A read operation typically asks for at most N bytes or N elements. It can return fewer than N without being an error.

~~~text
Request: read 100 bytes
Result:  received 40 bytes

This can happen because:
- only 40 bytes are currently ready,
- the source ends before 100 bytes,
- the API returns available data rather than waiting for the full count,
- the stream is non-blocking or follows specific rules.
~~~

Thus, if a protocol requires a full 100 bytes, the program must accumulate multiple reads or handle insufficient data. Never assume a single read always fills the buffer.

### 4.2. Read Can Return Partial Data

With files, pipes, or sockets, the returned byte count can be smaller than requested. The program must:

1. Track the number of bytes received.
2. Compute the remaining free buffer space.
3. Continue reading if needed and if the stream can still supply data.
4. Distinguish EOF, errors, and temporarily unavailable data.

Pseudocode for reading a full region:

~~~text
received = 0
while received < required:
    n = read(stream, buffer + received, required - received)

    if n > 0:
        received = received + n
    if EOF:
        handle insufficient data per protocol
    if error:
        handle error
    if would-block:
        wait for event and retry
~~~

This is a general pattern. How EOF, error, and would-block are signaled varies by API.

### 4.3. Element-Based vs. Byte-Based Reads

An API may read:

- Raw bytes.
- Fixed-size elements.
- A line of text.
- A formatted record.
- A complete protocol message.

Byte-level reads do not automatically understand line, record, or message boundaries. For example, a socket read can return part of a header, or coalesce data from multiple sends into a single receive. Higher protocol layers must handle framing themselves.

### 4.4. Blocking and Non-Blocking Reads

A **blocking read** may wait until data, EOF, or an error arrives per contract. A **non-blocking read** typically returns immediately if no data is currently available, yielding a status like would-block/try-again.

Never treat "no data yet" as EOF. With an open socket or pipe, more data may arrive later. Event-driven runtimes typically register for readiness notifications and retry reading once the source is ready.

## 5. Writing Data (`write`)

### 5.1. Write Can Also Transfer Only Part of the Data

A write operation requesting N bytes may accept only a subset. For example, a socket send buffer might accept 30 bytes when the program requested writing 100 bytes.

~~~text
Request: write 100 bytes
Result:  accepted 30 bytes

The program still has 70 bytes left to write.
~~~

If the API returns the accepted byte count, the caller must track the buffer offset and resume with the remaining bytes. With non-blocking output, the operation may return would-block when the underlying buffer is full.

### 5.2. Writing Complete Data

Pseudocode:

~~~text
sent = 0
while sent < total:
    n = write(stream, buffer + sent, total - sent)

    if n > 0:
        sent = sent + n
    if would-block:
        wait until stream is writable and retry
    if error:
        handle error and track already-sent data state
~~~

With some APIs, a successful write means only that data was copied into runtime or OS buffers. It does not prove the data reached the device or was durably stored.

### 5.3. Appending

Append mode directs new data to the end of the stream per API contract. It is useful for logs or append-only files. However, when multiple writers append concurrently, atomicity of individual writes and record ordering depend on platform, operation size, and API.

If records must not interleave or require global ordering, use writer coordination, record framing, or an appropriate write protocol.

### 5.4. Write Does Not Equal Durability

A write can pass through multiple layers:

~~~text
Program
    │
    ▼
Library/runtime buffer
    │ flush
    ▼
Operating system buffer
    │ device write
    ▼
Device cache / storage media
    │
    ▼
Data persisted per device guarantees
~~~

A write returning success may confirm only that one layer accepted the data. Flush usually pushes data out of the current layer's buffer to the layer below, without guaranteeing durable persistence on physical media. Durability requires platform- and device-specific storage synchronization mechanisms.

## 6. EOF: End of Data Stream

### 6.1. What Is EOF?

**EOF (End Of File/Stream)** indicates that the source has no more data remaining in the current stream. For regular files, EOF usually corresponds to the read position reaching the end of file content. For pipes or sockets, EOF can mean the sender closed the sending direction or the stream ended.

EOF is a state of the read stream, not necessarily an error. Programs must distinguish EOF from I/O errors.

### 6.2. EOF May Only Be Observed After an Extra Read

Some APIs set an EOF flag or return an EOF status only when the program attempts to read past the remaining data. Thus, right after reading the final byte, the EOF state may not yet be marked until the next read attempt.

~~~text
Content: [A][B][C]

Read 3 bytes -> receives A, B, C
EOF flag might still be unset

Next read -> no more data
EOF reported per API contract
~~~

Do not rely on one universal rule; check how the specific API represents EOF.

### 6.3. EOF on Sockets and Pipes

With stream-oriented socket interfaces, a zero-byte read result can indicate that the peer orderly closed the sending direction of the connection. With pipes, EOF appears once all write ends are closed and the buffer is drained.

If a writer remains open or the connection is still open, a read with no data is normally not EOF. It may be a would-block state or require waiting further.

### 6.4. EOF Differs from Empty Data

A valid message may have a zero-byte payload, or a record may represent an empty value. That differs from the stream having no more data. Protocols require framing or length fields to distinguish empty messages from stream termination.

## 7. Stream State and Errors

### 7.1. Common States

A stream may track:

- **Open/Closed:** whether the resource is open or closed.
- **Readable/Writable:** whether read/write operations are supported.
- **Position:** current logical position if applicable.
- **EOF:** confirmed that no further data remains.
- **Error:** a recent operation failed.
- **Would-block/Not-ready:** operation cannot proceed immediately on a non-blocking stream.
- **Timeout/Cancelled:** waiting timed out or was cancelled if supported by the API.

Not every API stores all state in one object. Some return status codes directly from each call; others store error/EOF flags for later inspection.

### 7.2. Distinguishing EOF, Error, and Would-Block

| Result | Meaning | Common Action |
|---|---|---|
| Data returned | Read received part or all of the data | Process actual bytes received |
| EOF | Source has no more data | Finish reading or handle end-of-stream |
| Error | Operation failed | Inspect cause, retry if appropriate, or close stream |
| Would-block | Cannot read/write immediately without waiting | Register/wait for readiness and retry |
| Timeout | Wait duration expired | Decide to retry, cancel, or report timeout |
| Cancelled | Operation cancelled per API mechanism | Clean up and do not treat result as success |

Never lump all "zero bytes received" cases into EOF. Doing so can cause the program to stop early when data simply has not arrived yet.

### 7.3. Errors Can Surface Late

With output buffering, a write call may succeed when data merely enters a buffer. The actual error might surface only at flush or close time. Therefore, programs must check the results of write, flush, and close according to the API contract.

### 7.4. Error State May Need Clearing or Recovery

Some APIs retain an error flag until reset/cleared or until the stream is reopened. If the program continues operating without handling the prior error state, subsequent reads/writes may not behave as expected.

Do not blindly clear error flags to "try again" without understanding the root cause and recoverability. A device failure or closed connection may not recover by resetting local flags.

## 8. Seek and Positional Access

### 8.1. What Is Seek?

**Seek** changes the stream's current position so the next read or write begins at a different offset. Common reference points:

- From the beginning of the stream.
- From the current position.
- From the end of the stream.

~~~text
Offset:  0   1   2   3   4   5   6   7
Data:   [A] [B] [C] [D] [E] [F] [G] [H]

seek(2, FROM_START)
              ▲
              Next position at offset 2
~~~

Seeking is useful for reading a header at the start of a file and then jumping to a record, or updating a specific region in place.

### 8.2. Seek Is Not Available on All Streams

Pipes, socket streams, and many sequential devices cannot rewind over already-consumed data. Seeking on such sources may be unsupported or return an error.

Some transform streams such as decompression or decryption may support limited seeking by building an index or reverting to checkpoints; never assume a transform stream's offset maps 1:1 to source offsets.

### 8.3. Offsets and Sizes

For binary files, offsets are typically byte counts from the start. Seeking beyond EOF can be valid in some cases, particularly when writing creates a *sparse region*. Reading from an unwritten gap may return EOF; writing there may extend the file per system rules.

Negative offsets, out-of-range offsets, or unaligned offsets relative to a format may be invalid. Check integer types and overflow when computing offsets from record sizes or indices.

### 8.4. Seeking in Text Streams

With multi-byte encodings or newline translation, character position and byte position differ. A text API may permit seeking only to position tokens previously obtained from a `tell` operation, or impose other restrictions.

Never add a character count to a position token assuming it produces a valid byte offset. If exact byte positioning is needed, use a binary stream and handle encoding explicitly per the format.

## 9. Tell: Retrieving the Current Position

A **tell** operation returns the current position according to the stream's rules. It is useful for:

- Saving the current read point.
- Recording where a record begins.
- Calculating bytes consumed in a binary format.
- Returning to an earlier position if the stream supports seek.

With buffered or text-transforming streams, the value from `tell` may be a logical position or an API-defined token, not necessarily the physical position of the underlying handle.

Example:

~~~text
position = tell(stream)
record = read_record(stream)

if re-reading is needed:
    seek(stream, position)
    record = read_record(stream)
~~~

This snippet is valid only when the stream supports seeking and the position is used per contract. With sockets or pipes, you cannot assume you can save a position and rewind.

## 10. Text Streams and Binary Streams

### 10.1. Binary Streams

Binary streams transfer data as raw bytes. The runtime does not interpret whether those bytes represent characters, integers, images, or data structures. The program or a higher formatting layer is responsible for interpretation.

Advantages:

- Exact byte-level control.
- Suitable for binary formats, protocols, and non-text data.
- Offsets usually have direct byte meaning.
- Avoids automatic newline or encoding conversions.

### 10.2. Text Streams

Text streams read/write text according to encoding and environment line-handling rules. They can:

- Decode bytes into characters when reading.
- Encode characters into bytes when writing.
- Convert newlines between internal representation and platform representation.
- Handle BOMs or encoding errors according to policy.

Text streams are convenient for text, but byte counts, character counts, and positions can diverge.

### 10.3. Encoding

A character can be encoded as one or more bytes. In UTF-8, encoded length varies per character. A read that splits mid-way through a multi-byte character sequence will not immediately produce valid text.

Therefore, when processing a text stream in chunks:

- The decoder must retain incomplete trailing bytes until the full character arrives.
- Never assume every byte equals one character.
- Define a clear policy for malformed byte sequences.
- When seeking, obey decoder boundaries and rules.

### 10.4. Newline Transformation

Platforms can use different line-ending conventions. Text streams may translate between internal newlines and file byte representations. Thus, the byte count in a file may differ from the newline character count observed by the program.

If a format requires exact bytes—such as network protocols or binary files—use binary mode and control output bytes explicitly.

## 11. Buffering and Flush

### 11.1. Why Is Buffering Needed?

I/O operations often carry a fixed per-call cost. If a program writes individual bytes one by one, overhead can be high. Buffers accumulate data and transfer it in larger chunks.

~~~text
Writing in small pieces
  A ─► B ─► C ─► D
      many I/O calls

Buffered writing
  A + B + C + D ─► single chunk transfer
~~~

### 11.2. Buffering Modes

| Mode | Description | Consequence |
|---|---|---|
| Full buffering | Accumulates data until the buffer is full or flushed | Efficient for block I/O; data may not reach destination immediately |
| Line buffering | Usually flushes upon encountering a newline boundary or specified conditions | Convenient for interactive output; API-dependent |
| Unbuffered | Passes data directly or nearly directly to the underlying layer | Can increase I/O call count; does not mean device persisted durably |

Not all streams support or use exactly these three modes. Runtimes may pick defaults based on destination type, such as a terminal versus a file.

### 11.3. Flush

**Flush** asks to push pending data from the stream's buffer down to the underlying layer per the API contract. It is useful when data must appear promptly, such as logs, interactive prompts, or request-response protocols.

Flush does not necessarily:

- Persist data durably to physical media.
- Guarantee the remote receiver has processed the data.
- Empty deeper buffers inside drivers, devices, or the network.

If durability is required, use storage synchronization or protocol-level acknowledgements as appropriate.

### 11.4. When Should You Flush?

- Before waiting for a response that depends on data just sent.
- When writing logs that must appear promptly for diagnostics.
- Before handing stream access over to another component per contract.
- When closing a stream, if the API does not auto-flush or if flush errors must be checked separately.

Flushing too frequently defeats the benefits of buffering. Choose flush boundaries according to latency and durability requirements.

## 12. Switching Between Reading and Writing on One Stream

### 12.1. Bidirectional Streams Require Mode-Switching Rules

A stream supporting both reading and writing may disallow arbitrary switching back and forth. The API may require:

- Flushing output before starting to read.
- Seeking or synchronizing position before changing direction.
- Ensuring the previous read operation has completed.
- Using two separate handles for input and output.

These rules keep the logical position, read buffer, and write buffer from drifting out of sync.

### 12.2. Read-Ahead Can Complicate Writing

Suppose a stream has read ahead a block into its buffer. The underlying position may have moved past the program's logical position. If the program writes directly to the underlying handle without synchronizing the stream, data may be written at an unintended offset.

Use API-supported mode-switching operations; do not mix wrapper access and raw handle access without synchronization.

### 12.3. Duplex Sockets

A bidirectional socket typically has independent send and receive directions. A program can send requests while still receiving data, while managing message ordering, framing, and closing each direction per protocol.

Closing the send direction does not necessarily close the receive direction immediately. Behavior depends on protocol and socket API.

## 13. Reading by Records and Framing

### 13.1. Byte Streams Have No Natural Message Boundaries

With stream sockets or pipes, one write by the sender does not necessarily match one read by the receiver. Data can be split or coalesced by buffers and the transport layer.

~~~text
Sender:
  write [HEADER + BODY]

Receiver might see:
  read [partial HEADER]
  read [remaining HEADER + partial BODY]
  read [remaining BODY]
~~~

Therefore, the application needs framing to know where a record or message ends.

### 13.2. Length-Prefixed Framing

A format can place a length field before the payload:

~~~text
[Length][Payload]

Example:
[0005][HELLO]
~~~

The reader must read the complete length field, validate bounds, and then accumulate the full payload byte count. Never allocate a buffer from an untrusted length field without validation, as malicious or corrupt input can declare huge sizes or trigger overflow.

### 13.3. Delimiter-Based Framing

Another format terminates records with a delimiter, such as a newline. The reader must accumulate data until the delimiter; a single read may contain part of a line or multiple lines.

If the payload itself can contain the delimiter, the protocol needs clear escaping or encoding rules.

### 13.4. EOF Mid-Record

If the stream ends after receiving only part of a header or payload, this may indicate truncated data rather than a clean end. Applications must distinguish valid EOF at record boundaries from mid-record EOF.

## 14. Multiple Execution Units Sharing One Stream

### 14.1. Shared Position Can Cause Races

If two threads read concurrently from a stream with a shared read position, they compete and each receives different slices depending on execution order. Likewise, multiple writers can interleave data or shift the write position unexpectedly.

~~~text
Thread A ── read(stream)
                   ▲
                   │ shared position
Thread B ── read(stream)
~~~

If deterministic read ordering is required, use a mutex, a single reader dispatching records, or an independent offset-based read API if supported by the stream.

### 14.2. Some APIs Offer Offset Operations Without Modifying the Cursor

Some systems provide explicit-offset read/write operations. These can avoid sharing the stream cursor, though atomicity, synchronization, and overlapping-write rules must still be respected.

Independent-offset reads do not by themselves guarantee consistent data if another thread is writing to that region concurrently.

### 14.3. Do Not Assume Multiple Handles Have Independent Positions

Multiple handles or wrappers can share underlying state, including file position or buffers. Opening/copying handles may carry different semantics across OSes and APIs.

To parallelize I/O by region, verify whether each worker has an independent cursor, uses explicit offsets, or needs synchronization. Never infer independence just from having distinct handle variables.

## 15. Lifetime, Ownership, and Closing Streams

### 15.1. Who Owns the Stream?

A stream may wrap an underlying resource. Determine:

- Who opens the resource?
- Who is responsible for flushing?
- Who is permitted to close?
- Are other components still using the stream?
- Do callbacks or async I/O operations still hold references to the stream?

Closing a stream while operations are pending can cause errors, cancellation, or API-dependent behavior.

### 15.2. Close Exactly Once

Closing a stream normally releases resources. Error, timeout, and cancellation paths must be designed to avoid double-closing or use-after-close.

Scoped management (scope guards, `finally`, `defer`, or equivalent) helps ensure close runs on every exit path. If stream ownership is transferred to another component, the original owner must not also close it.

### 15.3. Close Can Report Errors

Closing may perform a final flush or finalize communication with underlying layers. Hence close can sometimes surface write errors that previous write calls did not report. For important data, check the outcome of close instead of ignoring it.

## 16. Comprehensive Example: Copying a File

A file copy operation reads the source in chunks and writes to the destination:

~~~text
source = open_input(path_source)
destination = open_output(path_destination)

while true:
    n = read(source, buffer, BUFFER_SIZE)

    if n > 0:
        write_all(destination, buffer, n)
    if EOF:
        break
    if error:
        handle_read_error()
        stop

flush(destination)
close(source)
close(destination)
~~~

This is pseudocode. `write_all` must handle partial writes; the read loop must distinguish EOF from errors; and flush and close must be checked if data loss is unacceptable.

### 16.1. Why Read in Chunks?

Reading byte by byte can generate excessive I/O calls. A moderately sized buffer reduces overhead without holding the entire file in RAM. Optimal buffer size depends on device, API, caches, and workload.

### 16.2. What If the Source Is a Socket?

Sockets can return data in partial chunks and do not support seeking. If the data consists of messages, the program needs framing to identify boundaries. If the socket is non-blocking, it must wait for readiness when operations return would-block.

### 16.3. What If the Destination Is Buffered Output?

Writes may only place bytes into a buffer. Flush pushes data down to the next layer; close may perform a final flush and report errors. If confirmation that the receiver processed the data is required, a protocol-level acknowledgement is needed—local flushing alone is insufficient.

## 17. Diagnosing Read, Write, and Position Bugs

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Missing data after a single read | Partial read or source does not yet have enough data | Inspect actual bytes received and accumulation loop |
| Program stops reading too early | Confusing would-block with EOF | Distinguish not-ready status from EOF |
| Written data is incomplete | Partial write or flush/close error | Track bytes written and check every step |
| Data has not appeared at destination | Buffer not flushed or lower layer incomplete | Check buffering, flush, and acknowledgements |
| Seeking lands at wrong text position | Confusing characters with bytes or position tokens | Use proper text position APIs or binary streams |
| Re-reads stale data | Position not sought or buffer out of sync | Inspect logical position and underlying cursor |
| Two threads receive unpredictable data | Sharing read cursor without synchronization | Use single reader, locking, or independent offsets |
| Overwrites wrong region | Cursor shifted or improper read/write switch | Check open mode, position, and direction-switch rules |
| EOF mid-record | Truncated input or peer closed early | Inspect framing and record state |
| Close reports error after successful writes | Error surfaced only at flush/close | Handle end-of-stream errors and retry policy |

## 18. Checklist for Safe Stream Usage

1. **Identify the stream type.** File, pipe, socket, device, or transform stream?
2. **Identify permissions and open mode.** Read-only, write-only, bidirectional, append, text, or binary?
3. **Check seek support.** Never assume every stream has a rewindable position.
4. **Track actual byte counts.** Reads/writes can complete partially.
5. **Distinguish statuses.** Data, EOF, error, would-block, timeout, and cancellation are distinct outcomes.
6. **Understand buffering.** Distinguish data in application buffers, OS buffers, and data at the destination.
7. **Use proper encoding and framing.** Bytes, characters, lines, and messages have different boundaries.
8. **Synchronize shared positions.** Multiple readers/writers can race on cursors and buffers.
9. **Manage ownership/lifetime.** Close via the proper owner and never close while operations still use the stream.
10. **Check flush and close.** Errors can surface late at these steps.

## 19. Self-Check Questions

**Question 1.** What is a stream?

**Answer:** An abstraction representing a flow of data read from a source or written to a destination, such as a file, pipe, socket, device, or buffer.

**Question 2.** Do all streams support seek?

**Answer:** No. Files and memory streams typically support positioning; pipes and socket streams usually do not allow rewinding over consumed data.

**Question 3.** Why can logical position differ from the underlying handle's position?

**Answer:** Because the runtime or library may prefetch into a buffer. The underlying handle has advanced further than the amount of data actually consumed by the program.

**Question 4.** Is a read requesting 100 bytes that returns only 40 bytes necessarily an error?

**Answer:** No. Partial reads are valid behavior for many streams; the program must continue reading or handle EOF/would-block/error states.

**Question 5.** Does a successful write mean data is durable on the device?

**Answer:** Not necessarily. Data may only have been accepted into runtime or OS buffers; durability requires separate mechanisms.

**Question 6.** How does EOF differ from would-block?

**Answer:** EOF signals no further data remains; would-block signals the operation cannot proceed right now but data may arrive later.

**Question 7.** Why does a text stream offset not necessarily equal the character count?

**Answer:** Encodings can use multiple bytes per character, and text streams may perform newline conversions or maintain decoder state.

**Question 8.** Does flush always mean data has been written to physical storage media?

**Answer:** No. Flush typically pushes the current buffer down to the next layer; durability also depends on the OS, device, and storage sync mechanisms.

**Question 9.** Why do socket streams require framing?

**Answer:** Because send boundaries do not necessarily match receive boundaries; data can be split or coalesced. Framing lets the receiver determine message boundaries.

**Question 10.** What problem can arise when multiple threads read from a stream with a shared cursor?

**Answer:** Reads can race and consume data in unpredictable order; use a single reader, synchronization, or an appropriate offset-based API.

## 20. Summary of Key Concepts

Streams provide a unified interface for reading from sources and writing to destinations. To use them correctly, know which directions the stream supports, whether it is seekable, whether position is tracked in bytes or text tokens, and which layers perform buffering.

Reads and writes can complete partially. EOF differs from errors and would-block states. A successful write does not prove data reached the device or is durable; flush and close can also report errors. In text streams, encoding and newlines cause byte counts, character counts, and positions to diverge. With sockets/pipes, framing must be handled at the protocol layer.

When multiple execution units share a stream, manage cursors, buffers, ordering, and ownership carefully. Always inspect actual byte counts, handle every status separately, synchronize positions per the API contract, and close resources through the proper owner. This forms the foundation for understanding reading, writing, and position state in the runtime of programs and software in general.
