# Trade-offs Between Compression, Random Access, and Updates

## 1. Why Are Compact Data Representations Needed?

A data structure is not evaluated solely by comparison counts or update counts. How each value is stored also directly affects:

- RAM usage and storage capacity.
- The amount of data that must be read from disk or transmitted over the network.
- The ability to directly access the i-th element.
- The cost to insert, modify, or delete an element.
- CPU used for encoding, decoding, and index construction.

For example, an array of one million small integers might store each element in 64 bits under standard types. If every value only ranges from 0 to 1000, 10 bits already suffice to represent a value. **Bit packing** can reduce memory significantly, but modifying an element requires bit manipulation and handling elements that straddle two bytes.

A sorted sequence can store differences between consecutive elements instead of each absolute value. This usually compresses well when gaps are small, yet reading the i-th element may require accumulating differences from the start. Checkpoints bound the number of decoding steps.

This is the core theme of **compact representations**: choosing a representation that uses fewer bits/bytes while keeping required operations at an acceptable cost.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build a foundation through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the emphasis is on invariants, operations, and time/space complexity to select appropriate structures. This lesson in the **Compact Representations** chapter focuses on the trade-offs between compression, random access, and updates.

After this lesson, you will be able to:

1. Interpret basic metrics of a compressed representation.
2. Choose fixed-width bit packing when the value domain is known.
3. Explain the benefits and limitations of delta encoding.
4. Apply dictionary encoding and run-length encoding for suitable data.
5. Combine block compression with an offset index or checkpoints.
6. Analyze sequential read, random access, and update costs.
7. Select representations by workload rather than optimizing compression ratio alone.

## 2. Three Often-Conflicting Goals

Three primary goals:

1. **High compression:** reduce bits/bytes needed to store data.
2. **Fast random access:** retrieve an arbitrary element or region without decoding from the beginning.
3. **Cheap updates:** insert, modify, or delete without re-encoding too much data.

A representation can optimize two goals while making the third more expensive:

- Delta encoding compresses increasing sequences well, but random access requires prefix sums or checkpoints.
- Block compression allows decoding one block independently, but updating a block usually requires decompressing and recompressing the entire block.
- Bit packing saves memory, but inserting in the middle of an array may require shifting many bits.
- RLE is very compact when long runs exist, but continuously varying data can create many tiny runs.

No single compression format is best for every workload.

## 3. Measuring Representation Effectiveness

Let:

- \(S_{raw}\): raw data size.
- \(S_{encoded}\): encoded size, including metadata and indices.

**Compression ratio**:

\[
CR=\frac{S_{raw}}{S_{encoded}}.
\]

A larger CR means more compactly compressed data. Percentage saved can also be reported:

\[
Saving=1-\frac{S_{encoded}}{S_{raw}}.
\]

For example, 8 MB raw data, 2 MB encoded data:

- CR = 4:1.
- Saving = 75%.

Do not omit metadata. An offset array, dictionary, or checkpoint table can make actual size larger than the compressed payload alone.

### 3.1. Measuring Performance by Operation

At minimum, measure:

| Metric | Question |
| --- | --- |
| Sequential decode throughput | How many MB/s or elements/s can be decoded sequentially? |
| Random access latency | How long does reading an arbitrary element take? |
| Update latency | How long does modifying an element or a block take? |
| Insert/delete cost | Does inserting/deleting shift data or indices? |
| Peak memory | Are large temporary buffers needed during decode/recompress? |
| CPU cost | Does saving I/O cost too much CPU? |

Benchmarks must use the same data, hardware, and access patterns. A higher compression ratio does not automatically mean a faster system.

## 4. Choosing a Representation by Data Characteristics

| Data Characteristic | Representation to Consider |
| --- | --- |
| Integers with a small, fixed domain | Fixed-width bit packing |
| Increasing integers with small gaps | Delta encoding |
| Many repeated string values | Dictionary encoding |
| Many consecutive identical values | Run-length encoding (RLE) |
| Large datasets needing region seeking | Independent block compression |
| Sparse ID sets in an integer domain | Compressed bitmaps such as Roaring Bitmap |
| Fast access needed on a delta sequence | Checkpoints or block index |

Techniques can be combined. For instance, a block can contain delta-encoded integers, then be compressed independently with its offset stored in an index.

## 5. Fixed-Width Bit Packing

If all values lie within a small domain, each value can be given the exact number of bits required.

For a maximum non-negative value \(M\), the number of bits needed is:

\[
w=\lceil\log_2(M+1)\rceil.
\]

Examples:

| Value Domain | Minimum Bits |
| --- | ---: |
| 0–1 | 1 |
| 0–7 | 3 |
| 0–15 | 4 |
| 0–255 | 8 |
| 0–1000 | 10 |
| 0–65,535 | 16 |

If 64 bits are used for values in 0–1000, 54 bits per element are wasted. Bit packing uses 10 bits per value.

### 5.1. Theoretical Size

For n values of w bits each:

\[
S=\left\lceil\frac{nw}{8}\right\rceil\text{ bytes}.
\]

Excluding headers, alignment, and metadata. If n = 1,000,000 and w = 10, the payload requires about 1,250,000 bytes instead of 8,000,000 bytes when each value is stored in 64 bits.

### 5.2. Elements Crossing Byte Boundaries

Bit packing does not require each value to start at a byte boundary. For example, the second value may start at bit 3 of one byte and finish in the next byte. When reading or writing, the bytes spanning the bit field must be combined.

## 6. Implementing Fixed-Width Bit Packing

The code below uses little-endian bit ordering: lower bits of a value are placed at lower positions in the bit sequence. Each value occupies exactly `width` bits without byte alignment.

~~~python
def pack_unsigned(values, width):
    if not 1 <= width <= 64:
        raise ValueError("width must be in [1, 64]")

    mask = (1 << width) - 1
    output = bytearray((len(values) * width + 7) // 8)

    for index, value in enumerate(values):
        if type(value) is not int or not 0 <= value <= mask:
            raise ValueError("value does not fit in width bits")

        bit_offset = index * width
        byte_index = bit_offset // 8
        shift = bit_offset % 8
        byte_count = (shift + width + 7) // 8

        word = int.from_bytes(
            output[byte_index:byte_index + byte_count],
            "little",
        )
        word |= value << shift
        output[byte_index:byte_index + byte_count] = word.to_bytes(
            byte_count,
            "little",
        )

    return bytes(output)


def get_packed(data, index, count, width):
    if not 1 <= width <= 64:
        raise ValueError("width must be in [1, 64]")
    if not 0 <= index < count:
        raise IndexError("index out of range")
    if len(data) != (count * width + 7) // 8:
        raise ValueError("buffer size does not match count/width")

    bit_offset = index * width
    byte_index = bit_offset // 8
    shift = bit_offset % 8
    byte_count = (shift + width + 7) // 8

    word = int.from_bytes(
        data[byte_index:byte_index + byte_count],
        "little",
    )
    return (word >> shift) & ((1 << width) - 1)


def set_packed(data, index, count, width, value):
    if not 1 <= width <= 64:
        raise ValueError("width must be in [1, 64]")
    if not 0 <= index < count:
        raise IndexError("index out of range")
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError("value does not fit in width bits")
    if len(data) != (count * width + 7) // 8:
        raise ValueError("buffer size does not match count/width")

    bit_offset = index * width
    byte_index = bit_offset // 8
    shift = bit_offset % 8
    byte_count = (shift + width + 7) // 8

    word = int.from_bytes(
        data[byte_index:byte_index + byte_count],
        "little",
    )
    field_mask = ((1 << width) - 1) << shift
    word = (word & ~field_mask) | (value << shift)
    data[byte_index:byte_index + byte_count] = word.to_bytes(
        byte_count,
        "little",
    )
~~~

### 6.1. Usage Example

~~~python
values = [3, 17, 1000, 7, 255]
width = 10
packed = bytearray(pack_unsigned(values, width))

decoded = [
    get_packed(packed, index, len(values), width)
    for index in range(len(values))
]
assert decoded == values

set_packed(packed, 2, len(values), width, 42)
assert get_packed(packed, 2, len(values), width) == 42
assert get_packed(packed, 1, len(values), width) == 17
~~~

`set_packed` requires a mutable buffer such as `bytearray`. `pack_unsigned` returns immutable `bytes`; the example converts the result to a `bytearray` before modifying it.

### 6.2. Cost

- Encoding n values: O(n).
- Reading one value: O(1) operations over at most a fixed number of bytes when width ≤ 64.
- Writing one value: O(1) operations over the bytes spanning the bit field.
- Inserting/deleting in the middle: typically O(n) due to shifting trailing bit fields.
- Payload memory: O(nw) bits.

The Python implementation creates temporary integers and bytearray slices. High-performance systems commonly use SIMD, word-sized loads/stores, or native libraries.

## 7. Variable-Byte Integers and Varint

Fixed-width allocates the same number of bits for every value. If small numbers appear frequently alongside a few large values, variable-length encoding can be used.

Varint splits an integer into 7-bit groups:

- The low 7 bits carry payload.
- The highest bit (continuation bit) is 1 if another group follows.
- The final byte has continuation bit 0.

Smaller numbers generally use fewer bytes. For example, 1 through 127 take one byte; 128 through 16,383 take two bytes.

### 7.1. Encoding and Decoding uint64

~~~python
def encode_varint(value):
    if type(value) is not int or not 0 <= value < (1 << 64):
        raise ValueError("value must be uint64")

    output = bytearray()
    while value >= 0x80:
        output.append((value & 0x7F) | 0x80)
        value >>= 7
    output.append(value)
    return bytes(output)


def decode_varint(data, offset=0):
    value = 0

    for group in range(10):
        if offset >= len(data):
            raise ValueError("truncated varint")

        byte = data[offset]
        offset += 1

        if group == 9 and byte > 1:
            raise ValueError("varint exceeds uint64")

        value |= (byte & 0x7F) << (7 * group)
        if byte < 0x80:
            return value, offset

    raise ValueError("varint too long")
~~~

### 7.2. Example

~~~python
numbers = [0, 1, 127, 128, 300, 16_384, 1_000_000]
encoded = b"".join(encode_varint(value) for value in numbers)

decoded = []
offset = 0
while offset < len(encoded):
    value, offset = decode_varint(encoded, offset)
    decoded.append(value)

assert decoded == numbers
~~~

### 7.3. Trade-offs

- Small values save bytes.
- Sequential encoding/decoding is simple.
- Each value has a different length, so the offset of element i cannot be computed as i times a constant.
- Random access requires an offset table, checkpoints, or a block index.
- Large values can use more bytes than a narrow fixed-width integer if the domain is known.

Varint is commonly used in protobuf, logs, posting lists, and integer storage formats.

## 8. Delta Encoding for Increasing Sequences

If a numeric sequence is sorted increasing or non-decreasing:

\[
x_0,x_1,\ldots,x_{n-1},
\]

we can store:

\[
x_0,\quad \Delta_i=x_i-x_{i-1}\quad(i>0).
\]

Example:

~~~text
Original values: 100, 103, 105, 110, 111
Deltas:          100,   3,   2,   5,   1
~~~

When gaps are small, deltas can typically be encoded with varint in fewer bytes than absolute numbers.

### 8.1. Sequential Reconstruction

~~~python
def encode_deltas(values):
    values = list(values)
    if not values:
        return []

    if any(value < 0 for value in values):
        raise ValueError("only non-negative integers supported")
    if any(values[i] < values[i - 1] for i in range(1, len(values))):
        raise ValueError("sequence must be non-decreasing")

    deltas = [values[0]]
    deltas.extend(
        values[i] - values[i - 1]
        for i in range(1, len(values))
    )
    return deltas


def decode_deltas(deltas):
    values = []
    current = 0
    for delta in deltas:
        current += delta
        values.append(current)
    return values


source = [100, 103, 105, 110, 111]
delta_values = encode_deltas(source)
assert decode_deltas(delta_values) == source
~~~

### 8.2. The Random Access Problem

To retrieve x_i from a delta array, we must compute:

\[
x_i=\sum_{j=0}^{i}\Delta_j.
\]

Without metadata, accessing the last element can require summing O(n) deltas. Delta encoding saves space but makes random access expensive.

## 9. Checkpoints for Delta Sequences

Checkpoints store periodic absolute values and their corresponding byte positions. To read an element, jump to the nearest checkpoint and decode a short segment.

Choose stride B:

- Store checkpoints at indices 0, B, 2B, ...
- Each checkpoint stores the index, absolute value, and byte offset right after that element's delta code.
- To retrieve element i, start from checkpoint \(\lfloor i/B\rfloor B\) and decode at most B − 1 deltas.

### 9.1. Delta Sequence with Checkpoints

~~~python
class DeltaSequence:
    def __init__(self, values, stride=128):
        if stride < 1:
            raise ValueError("stride must be positive")
        values = list(values)
        if any(value < 0 for value in values):
            raise ValueError("only non-negative integers supported")
        if any(values[i] < values[i - 1] for i in range(1, len(values))):
            raise ValueError("sequence must be non-decreasing")

        self.count = len(values)
        self.stride = stride
        self.data = bytearray()
        self.checkpoints = []
        previous = 0

        for index, value in enumerate(values):
            delta = value - previous
            self.data.extend(encode_varint(delta))
            previous = value

            if index % stride == 0:
                self.checkpoints.append(
                    (index, value, len(self.data))
                )

    def get(self, index):
        if not 0 <= index < self.count:
            raise IndexError("index out of range")

        checkpoint_index = index // self.stride
        start_index, value, offset = self.checkpoints[checkpoint_index]

        if index == start_index:
            return value

        for _ in range(start_index + 1, index + 1):
            delta, offset = decode_varint(self.data, offset)
            value += delta
        return value
~~~

### 9.2. Stride Trade-offs

| Stride B | Metadata | Deltas Decoded on `get` |
| --- | --- | --- |
| Small | Many checkpoints | Few |
| Large | Few checkpoints | Many |

For a fixed B:

- Checkpoint storage: O(n/B).
- Random access: O(B) varint decodes after locating the checkpoint.
- Sequential scan of the full sequence: O(n).
- Modifying one delta directly without compensating the next delta alters all subsequent absolute values in the suffix. To edit a single absolute value x_i while keeping later values intact, typically delta_i and delta_(i+1) must be updated; trailing byte offsets may still shift if varint lengths change.

## 10. Delta-of-Delta for Time Series

Timestamp series often have relatively stable intervals. Instead of storing deltas, store the change between consecutive deltas:

\[
\Delta_i=x_i-x_{i-1}
\]

\[
\Delta^2_i=\Delta_i-\Delta_{i-1}.
\]

Example with timestamps spaced roughly 1000 ms apart:

~~~text
Timestamp:      1000, 2001, 3001, 4002, 5002
Delta:             -, 1001, 1000, 1001, 1000
Delta-of-delta:    -,    -,   -1,    1,   -1
~~~

Delta-of-deltas near 0 can be encoded very compactly using signed integer coding such as ZigZag followed by varint.

### 10.1. When Does It Fit?

- Timestamps or counters growing at a nearly steady rate.
- Data appended in chronological order.
- Sequential decoding per block is acceptable.
- Random access is infrequent or checkpoints are present.

If intervals fluctuate erratically, delta-of-delta may not be smaller than delta. Measure on real data.

## 11. Dictionary Encoding

When many records repeat strings or categories, storing the full string in every row is wasteful. Dictionary encoding assigns each unique value an integer ID:

~~~text
Values:     "red", "blue", "red", "green", "blue"
Dictionary:
  0 -> "red"
  1 -> "blue"
  2 -> "green"

IDs:        0, 1, 0, 2, 1
~~~

If the dictionary has D unique values and n rows, the ID payload can use about \(\lceil\log_2 D\rceil\) bits per row via bit packing.

### 11.1. Example

~~~python
def dictionary_encode(values):
    dictionary = []
    ids_by_value = {}
    ids = []

    for value in values:
        if value not in ids_by_value:
            ids_by_value[value] = len(dictionary)
            dictionary.append(value)
        ids.append(ids_by_value[value])

    return dictionary, ids


def dictionary_decode(dictionary, ids):
    return [dictionary[value_id] for value_id in ids]


colors = ["red", "blue", "red", "green", "blue"]
dictionary, ids = dictionary_encode(colors)
assert dictionary_decode(dictionary, ids) == colors
~~~

### 11.2. Advantages

- Long strings are stored once.
- Small integer IDs are easy to bit-pack and compare.
- Rows can be filtered by ID before decoding strings.
- Useful for categorical columns in columnar storage.

### 11.3. Update Limitations

- New values require adding entries to the dictionary.
- If IDs use a fixed bit width and the unique count exceeds the threshold, the width must be increased or IDs re-encoded.
- Deleting entries can leave gaps in IDs; compacting the dictionary may require remapping many rows.
- Large dictionaries increase metadata and cache footprint.

In append-only systems, IDs can remain stable while tolerating unused entries. For update-heavy data, versioning policies or per-block dictionaries are needed.

## 12. Run-Length Encoding (RLE)

RLE replaces a run of identical consecutive values with a `(value, count)` pair:

~~~text
Input:  A A A A B B C C C A
RLE:   (A,4), (B,2), (C,3), (A,1)
~~~

RLE works well when the data has long runs. If values alternate continuously, each element can become its own run and metadata increases the overall size.

### 12.1. Encoding and Decoding

~~~python
def rle_encode(values):
    values = list(values)
    if not values:
        return []

    runs = []
    current = values[0]
    count = 1

    for value in values[1:]:
        if value == current:
            count += 1
        else:
            runs.append((current, count))
            current = value
            count = 1

    runs.append((current, count))
    return runs


def rle_decode(runs):
    output = []
    for value, count in runs:
        if count < 0:
            raise ValueError("run length cannot be negative")
        output.extend([value] * count)
    return output


source = [0, 0, 0, 1, 1, 2, 2, 2, 2, 0]
encoded = rle_encode(source)
assert rle_decode(encoded) == source
~~~

### 12.2. Random Access

If only `(value, count)` pairs are stored, retrieving element at index i requires walking the runs and summing lengths. Prefix end positions can be built:

~~~python
from bisect import bisect_right


class IndexedRLE:
    def __init__(self, runs):
        self.runs = list(runs)
        self.ends = []
        total = 0

        for _, count in self.runs:
            if count <= 0:
                raise ValueError("run length must be positive")
            total += count
            self.ends.append(total)

        self.count = total

    def get(self, index):
        if not 0 <= index < self.count:
            raise IndexError("index out of range")
        run_index = bisect_right(self.ends, index)
        return self.runs[run_index][0]
~~~

With a prefix index:

- Index construction: O(r), where r is the number of runs.
- Random access: O(log r) via binary search.
- Index memory: O(r).
- Modifying an element: may split a run into up to three runs, then update the prefix index; a simple prefix array may need O(r) shifting/updating.

## 13. Block Compression

A continuous compressed stream typically requires decoding from the start to reach a midpoint. Block compression partitions data into independent blocks:

~~~text
Raw data:
|---------- block 0 ----------|
                              |---------- block 1 ----------|
                                                            |---------- block 2 ----------|

Encoded:
| compressed 0 | compressed 1 | compressed 2 |
       ^              ^              ^
     offset[0]     offset[1]     offset[2]
~~~

Each block is compressed separately and its offset/length is recorded in an index. To read a region:

1. Identify the block containing the target byte or element.
2. Seek to the block's offset.
3. Decompress that block.
4. Return the required slice.

### 13.1. Example with zlib

~~~python
import zlib


def compress_blocks(data, block_size=64 * 1024):
    if block_size <= 0:
        raise ValueError("block_size must be positive")

    encoded = bytearray()
    offsets = []

    for start in range(0, len(data), block_size):
        block = data[start:start + block_size]
        offsets.append(len(encoded))
        encoded.extend(zlib.compress(block))

    offsets.append(len(encoded))
    return bytes(encoded), offsets


def read_compressed_block(encoded, offsets, block_index):
    if not 0 <= block_index < len(offsets) - 1:
        raise IndexError("block index out of range")

    start = offsets[block_index]
    end = offsets[block_index + 1]
    return zlib.decompress(encoded[start:end])


raw = (b"data structures " * 20_000)
compressed, offsets = compress_blocks(raw, block_size=4096)
restored = b"".join(
    read_compressed_block(compressed, offsets, i)
    for i in range(len(offsets) - 1)
)
assert restored == raw
~~~

### 13.2. Block Size

| Small Blocks | Large Blocks |
| --- | --- |
| Cheaper seeks and local updates | Potentially better compression ratio |
| More headers/offsets | Less metadata |
| Less data decoded per read | A small read may decode excess data |
| More codec invocations | Higher per-block decode latency |

Block size should be chosen based on query size, cache, codec, and metadata cost.

### 13.3. Updating Blocks

To modify data within a block:

1. Read and decompress the block.
2. Edit the raw data in the block.
3. Recompress the block.
4. Write the new block and update offsets/lengths.

If the compressed block size changes, subsequent offsets may have to be updated. Storage engines can use page tables, append-only files, extent indices, or B-trees to avoid rewriting the entire file.

## 14. Offset Index for Variable-Length Data

Varint and variable-length encodings save space but lack a formula `offset = index * fixed_width`. To access the i-th element directly, offsets of individual elements can be stored:

~~~python
def encode_varint_sequence(values):
    payload = bytearray()
    offsets = []

    for value in values:
        offsets.append(len(payload))
        payload.extend(encode_varint(value))

    return bytes(payload), offsets


def get_varint_at(payload, offsets, index):
    if not 0 <= index < len(offsets):
        raise IndexError("index out of range")
    value, _ = decode_varint(payload, offsets[index])
    return value


values = [1, 128, 300, 7, 50_000]
payload, offsets = encode_varint_sequence(values)
assert [get_varint_at(payload, offsets, i) for i in range(len(values))] == values
~~~

An offset index gives O(1) access to the starting byte position, followed by decoding one varint of at most 10 bytes in the uint64 example. In return, every element must store an offset, which can negate compression savings.

An intermediate option is storing checkpoints every B elements. Then:

- Metadata drops from O(n) to O(n/B).
- Locating an element decodes at most B − 1 values past the checkpoint.
- Access is no longer O(1), yet the amount of work is bounded.

## 15. Bitmaps and Compressed Bitmaps

A bitmap represents a subset of an integer domain using one bit per value:

- Bit i = 1 if i is in the set.
- Bit i = 0 if i is not in the set.

For universe U, a raw bitmap uses U bits. Membership and toggling a bit are O(1); union, intersection, and difference can be processed via word-level operations.

### 15.1. When Is a Bitmap Compact?

If the set is fairly dense in universe U, a bitmap is usually very efficient. For example, 1 million IDs in a universe of 2 million require only 250 KB of bitmap payload.

If there are only 100 IDs in a 2³² universe, a raw bitmap takes 512 MiB and is very wasteful.

### 15.2. Roaring Bitmap

Roaring Bitmap partitions the universe into chunks by high bits. Each chunk selects a container type suited to its density:

- Array container for sparse elements.
- Bitmap container for dense chunks.
- Run container for contiguous runs.

By choosing representations per chunk, Roaring generally balances footprint and set operations well. It still incurs metadata and container conversion rules; actual cost depends on ID distribution.

### 15.3. Access and Updates

| Representation | Membership | Add/Remove | Union/Intersection |
| --- | --- | --- | --- |
| Raw bitmap | O(1) | O(1) bit update | Fast word-wise, O(U / word_size) |
| Sorted integer array | O(log n) | O(n) element shifting | Linear merge possible |
| Hash set | O(1) expected | O(1) expected | Depends on set size |
| Roaring Bitmap | Generally fast | Container update | Container-specific algorithms |

If the workload consists mainly of set operations on integer IDs, a compressed bitmap can fit better than a general-purpose byte codec.

## 16. Succinct Bit Vectors: Rank and Select

A bit vector stores n bits. Beyond accessing bit i, some structures require:

- rank1(i): number of `1` bits from the start up to position i under a defined boundary convention.
- select1(k): position of the k-th `1` bit.

Rank/select appear in succinct data structures, compressed text indices, and compact tree representations.

To support fast rank, the bit vector can be divided into blocks and the cumulative count of `1` bits before each block stored:

1. Locate the block containing i.
2. Read the block's prefix count.
3. Count `1` bits in the remaining part of the block.

Metadata increases memory slightly, while avoiding scanning from the beginning of the entire bit vector. Optimized succinct implementations also use sub-blocks and lookup tables to lower overhead.

This is another example of the same principle: adding a small amount of metadata to reduce access time.

## 17. Updates on Compact Representations

Update cost depends on whether data is fixed-length or variable-length and how metadata is organized.

| Representation | Modify One Value | Insert/Delete in Middle | Reason |
| --- | --- | --- | --- |
| Fixed-width bit packing | O(1) bit field | Typically O(n) | Trailing fields must shift |
| Concatenated varints | O(k) if same byte length; O(n) if length changes | O(n) due to byte shifting | Subsequent offsets change |
| Delta encoding | Editing an absolute value usually updates two adjacent deltas; editing a delta directly affects the suffix | Insert/delete can change suffix offsets and require re-encoding a region | Absolute values are recovered via prefix sum |
| Delta + checkpoint | Edit within block then update checkpoint | Re-encode block or suffix | Checkpoints bound decoding scope |
| Dictionary encoding | O(1) if ID exists and width unchanged | Usually append ID | New dictionary entries may force width increase |
| RLE | Editing a run may split/merge | Alters runs and prefix index | Run boundaries change |
| Block compression | Decompress/edit/recompress block | May need to update offset index | Independent blocks bound scope |
| Bitmap | O(1) bit update | No concept of shifting elements | Bit position is tied to key |

### 17.1. In-Place Updates

In-place updates work well when:

- Field lengths do not change.
- Old snapshots do not need to be retained.
- Bytes/bits can be modified at a known position.
- Metadata does not shift or is cheap to update.

Fixed-width bit packing is an example: modifying one value does not alter the offsets of remaining values.

### 17.2. Append-Only Updates

For logs or time series, append-only is usually simpler than mid-sequence insertion:

- Append new deltas at the end.
- Write periodic checkpoints.
- Close a block once it hits a threshold.
- Compress the closed block.
- Use an index to locate blocks.

Append-only avoids shifting already encoded data. When historical data must be corrected, correction records or new block versions can be written.

### 17.3. Immutable Block Replacement

A safe update strategy is creating a new block to replace an old block and updating the index/root. Existing readers continue using the old block; new readers see the new block. This combines compact representations with copy-on-write or persistent metadata trees.

## 18. Choosing Block Size and Checkpoint Stride

Block size and checkpoint stride are critical design parameters:

| Increasing Size | Benefit | Cost |
| --- | --- | --- |
| Compression block | Fewer headers, potentially better compression | Seeks decode excess data; block updates are costlier |
| Delta checkpoint stride | Less metadata | More deltas must be decoded |
| RLE run grouping | Can merge segments | Local updates may shift boundaries |

### 18.1. A Practical Selection Method

1. Measure common query sizes.
2. Set latency targets for random access.
3. Measure sequential decode throughput.
4. Measure metadata size and compression ratio.
5. Test several block sizes/strides on representative data.
6. Benchmark mixed read/write workloads as well.

For example, if queries commonly read 4 KB and need fast seeks, a 1 MB block may decode far too much extra data. If data is mostly scanned sequentially, larger blocks can lower metadata and improve compression ratio.

## 19. Summary Complexity Table

The bounds below assume fixed-width values, block indices, or required metadata are already built. Codec and payload costs can depend on actual data sizes.

| Representation | Sequential Read | Random Access | Modify One Value | Insert/Delete in Middle |
| --- | --- | --- | --- | --- |
| 64-bit array | O(n) | O(1) | O(1) | O(n) |
| Fixed-width packed | O(n) | O(1) | O(1) | O(n) |
| Unindexed varint | O(n) | O(n) to find offset | Length-dependent | O(n) |
| Varint + offset array | O(n) | O(1) + decode at most 10 bytes (uint64) | Potentially O(n) if length changes | O(n) |
| Delta without checkpoints | O(n) | O(n) prefix decode | Potentially O(n) suffix | Potentially O(n) suffix |
| Delta + checkpoint B | O(n) | O(B) | O(B) or re-encode block | Block-dependent |
| RLE + prefix index | O(n) output | O(log r) | Potentially O(r) index update | Potentially O(r) |
| Independent compressed blocks | O(n) | O(block decode) after index | O(block decode + recompress) | Requires offset/index management |
| Bitmap | O(U / word_size) scan | O(1) bit | O(1) | Does not shift elements |

Do not directly equate O(1) in bit packing with O(1) in an array without considering decoding, bounds checks, memory bandwidth, and cache behavior. Big-O only describes scaling trends with input size.

## 20. Benchmarking and Verification

A useful benchmark should separate workloads:

### 20.1. Read Workloads

- Full sequential scan.
- Uniform random reads.
- Skewed random reads (hot keys).
- Contiguous range reads.
- Reading first/last elements or specific blocks.

### 20.2. Write Workloads

- In-place edit keeping the same length.
- Varint edit changing byte count.
- Append at the end.
- Insert/delete in the middle.
- Block update followed by recompression.
- Adding a new category to a dictionary.

### 20.3. Metrics to Collect

- Payload and metadata sizes.
- Compression ratio and percentage saved.
- Read/write throughput.
- p50, p95, and p99 latencies.
- CPU time for encode/decode.
- Peak resident memory and allocations.
- Actual bytes copied or rewritten on update.

### 20.4. Ensuring Fair Comparisons

- Use the same dataset and identical access order.
- Warm up caches consistently.
- Separate index build time from query time, reporting both.
- Measure both cold-cache and warm-cache if disk I/O is involved.
- Run enough iterations and report median/percentiles rather than a single sample.
- Verify decoded data correctness via checksums or comparison against the original source.

## 21. Entropy Coding and General Compression

Techniques like Huffman coding or arithmetic/range coding assign shorter codes to frequent symbols and longer codes to rare symbols.

If symbol probabilities are p(x), Shannon entropy:

\[
H(X)=-\sum_x p(x)\log_2 p(x)
\]

gives the theoretical average lower bound on bits per symbol when encoding symbols under an accurate probability model.

### 21.1. Huffman Coding

Huffman produces a prefix code: no symbol's code is a prefix of another symbol's code. This allows sequential decoding without delimiters between codes.

Pros:

- Compresses well when symbol frequencies are skewed.
- Efficient sequential decoding with appropriate lookup tables.
- Usable inside block codecs.

Cons:

- Variable-length codes mean random access to the i-th symbol needs a starting point or decoding from earlier positions.
- Frequency updates can invalidate the codebook.
- The code tree/table must be stored or reconstructed.

### 21.2. Combining with Blocks

Practical formats often split data into independent blocks, building a codebook per block or using a fixed codebook. An offset index jumps to the block; the decoder only needs that block's codebook and data.

Independent blocks limit decoding and update scope, in exchange for potentially lower compression ratio because each block has less data for statistical modeling.

## 22. Common Mistakes When Choosing Compact Representations

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Measuring compression ratio only | May pick a codec with sluggish reads/writes | Measure random access, updates, CPU, and peak memory |
| Choosing bit width smaller than max value | Overflow or bit loss | Validate domain before encoding |
| Forgetting elements crossing byte boundaries | Wrong bit-field reads/writes | Compute byte span from bit offset and width |
| Assuming varint has fixed offsets | Wrong element position calculation | Use an offset table or checkpoints |
| Using delta on unordered sequences | Deltas can be negative/large and compress poorly | Check monotonicity or use signed coding |
| Omitting checkpoints | Random access decodes from the start | Pick stride according to latency budget |
| Dictionary ID exceeds width | Cannot represent new categories | Widen bit width or use block dictionaries/versioning |
| Using RLE on data with few long runs | Metadata may exceed raw data | Measure run counts and choose suitable representation |
| Compressing entire stream as one block | Seeks and updates decode too much | Use independent blocks |
| Blocks too small | Headers and metadata grow, poor compression | Benchmark multiple block sizes |
| Blocks too large | Expensive random reads and updates | Size according to query size |
| Updating a mid-buffer varint without fixing offsets | All subsequent positions can break | Update index or use blocks/append-only |
| Excluding metadata from measurements | Underestimates real footprint | Measure payload plus indices, dictionary, and headers |
| Assuming raw bitmaps are always compact | Sparse sets consume O(U) bits | Use sparse/compressed bitmaps |
| Not verifying decoded data | Silent corruption hard to detect | Checksums, round-trip tests, and boundary tests |

## 23. Mini Project: Storing a Time-Ordered Event Index

**Context:** A service stores tens of millions of events with increasing timestamps and repeated categories, needing two query types: time-range scans and reading an event at an arbitrary index.

### 23.1. Requirements

- Timestamps are stored in non-decreasing order.
- Categories are encoded with dictionary IDs.
- Timestamps use delta + varint.
- Checkpoints allow retrieving timestamp at index i without decoding from the start.
- Payloads are split into independent blocks for region reads.
- Each block has an offset index.
- Checksums or round-trip comparisons detect corruption.

### 23.2. Proposed Design

1. Sort events by timestamp.
2. Build a dictionary for categories.
3. Encode timestamps as deltas.
4. Encode deltas with varint.
5. Store a checkpoint every B events.
6. Group records into blocks of target size.
7. Compress each block independently.
8. Store offset, event count, and min/max timestamps for each block.

Per-block min/max metadata lets queries skip blocks outside the target time range. Offsets seek to a block; checkpoints seek to an event inside the block.

### 23.3. Updates

For new events with timestamps greater than or equal to the last timestamp:

- Append delta to the current block.
- When the block fills, close, compress, and index it.
- Start a new block with its first absolute timestamp.

If an older event needs modification, decompress its block, update the record, and recompress the block. If size changes, update the offset index or write the new block to an append-only area and swap the metadata pointer.

### 23.4. Completion Criteria

The project meets requirements when:

- Full decoding reproduces the original data identically.
- Random access decodes only the relevant checkpoint/block.
- Range queries skip out-of-range blocks.
- Reported compression ratio includes metadata.
- Random read latency, sequential throughput, and block update cost are measured.

## 24. Self-Practice Exercises and Hints

### Exercise 1 — Compression Ratio

Raw data is 12 MB, encoded data is 3 MB. What is the compression ratio?

**Hint:** 4:1.

### Exercise 2 — Bit Width

To store values from 0 to 1000, what is the minimum number of bits required?

**Hint:** 10 bits because \(2^{10}=1024\).

### Exercise 3 — Bit Packing

Roughly how many payload bytes do one million 10-bit values need?

**Hint:** 1,250,000 bytes.

### Exercise 4 — Fixed Width

Why can bit packing get the i-th element in O(1)?

**Hint:** Bit offset is i times width; only a fixed number of bytes needs to be read.

### Exercise 5 — Mid-Array Insertion

Why is inserting into the middle of a packed array typically O(n)?

**Hint:** Bit fields after the insertion point must shift.

### Exercise 6 — Varint

Does a small integer typically use fewer or more bytes than a large integer?

**Hint:** Fewer bytes.

### Exercise 7 — Varint Random Access

Why can't `index * width` locate the i-th varint?

**Hint:** Each varint has a different length.

### Exercise 8 — Delta

What delta sequence corresponds to 100, 103, 105, 110?

**Hint:** 100, 3, 2, 5.

### Exercise 9 — Delta Access

Without checkpoints, how many steps may be needed to retrieve the last element of a delta sequence?

**Hint:** O(n) cumulative additions.

### Exercise 10 — Checkpoint

To what extent does checkpoint stride B = 64 bound the number of deltas decoded during random access?

**Hint:** At most 63 deltas after the checkpoint.

### Exercise 11 — Delta-of-Delta

When are delta-of-deltas likely to be small?

**Hint:** When intervals between consecutive timestamps are nearly steady.

### Exercise 12 — Dictionary

A column has 1 million rows but only 8 categories. What is the minimum bit width per ID?

**Hint:** 3 bits.

### Exercise 13 — Dictionary Updates

What happens if new categories are added to a dictionary such that IDs exceed the current width's range?

**Hint:** Increase width or move to a new block/version.

### Exercise 14 — RLE

When does RLE perform best?

**Hint:** Long consecutive runs of the same value.

### Exercise 15 — RLE Random Access

How does a prefix-end index locate the run containing an index?

**Hint:** Binary search over the cumulative run-ends array.

### Exercise 16 — Block Compression

Why do independent blocks support seeking better than a single continuous compressed stream?

**Hint:** Decoding can start at the block boundary instead of the beginning of the entire stream.

### Exercise 17 — Block Size

What drawback do overly large blocks create for random access?

**Hint:** Excess unneeded data must be decoded.

### Exercise 18 — Bitmap

How many bits does a raw bitmap for universe U use?

**Hint:** U bits.

### Exercise 19 — Roaring

Why does Roaring choose multiple container types?

**Hint:** Sparse, dense, and run-heavy chunks need different representations.

### Exercise 20 — Choosing a Representation

A nearly steadily increasing timestamp series needs random reads every few hundred elements. Which techniques can be combined?

**Hint:** Delta + varint + checkpoints.

## 25. Checklist and Summary

Before choosing a compact representation, check:

1. **Value range:** what are the minimum and maximum values?
2. **Distribution:** are small values, repetitions, or long runs frequent?
3. **Access pattern:** sequential, random, or range queries?
4. **Update pattern:** in-place edits, appends, or mid-sequence inserts/deletes?
5. **Bit width:** can a fixed width represent every value?
6. **Variable length:** is there an offset table or checkpoint?
7. **Delta:** is data ordered and are deltas small?
8. **Dictionary:** is cardinality small relative to record count?
9. **RLE:** are run lengths long enough?
10. **Block:** does block size match queries and updates?
11. **Metadata:** are offsets, checkpoints, dictionaries, and headers counted?
12. **CPU:** does encode/decode increase latency?
13. **Memory:** are there large temporary buffers or high peak memory?
14. **Update amplification:** how much data is copied/rewritten per logical change?
15. **Correctness:** are there round-trip and boundary tests?
16. **Benchmark:** have real workloads and p95/p99 been measured?

### Key Points to Remember

- High compression, fast random access, and cheap updates are typically three competing goals.
- Fixed-width bit packing fits narrow, stable value domains.
- Varint saves space on small numbers but requires offsets/checkpoints for random access.
- Delta encoding suits increasing sequences with small gaps; checkpoints bound prefix decoding.
- Dictionary encoding reduces repeated strings/categories; ID width and dictionary lifecycle require management.
- RLE works well with long runs; a prefix index enables positional access.
- Independent block compression bounds decode and update scope.
- Bitmaps fit dense sets; Roaring chooses containers per chunk density.
- Slightly more metadata can drastically cut access time.
- Measure payload plus metadata, CPU, latency, and update costs on real workloads.

**Conclusion:** Compact representations are not just about shrinking byte counts. Fixed-width packing keeps random access and single-field edits fast when domains are stable; varint, delta, dictionary, and RLE can compress better but need indices or checkpoints for random access. Block compression bounds how much data must be decoded and rewritten, while bitmaps/Roaring fit integer ID sets. Choose a codec based on data distribution, access patterns, and update frequency; measure metadata, CPU, peak memory, and latency before deciding.
