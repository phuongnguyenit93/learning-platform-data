# Text Files, Binary Files, and Data Interchange Formats

When a program saves configuration, exports a report, or sends data to another service, the content must exist **beyond the lifetime of variables in RAM**. An application can write a file and exit; a subsequent run reads it back to restore information. Yet a file on disk holds only a **sequence of bytes**: computers need conventions to know which bytes represent text, numbers, images, records, or nested structures.

In the **Persistent Data** chapter of computer science fundamentals, this lesson moves from **bits → bytes → files → encodings → structures → interchange contracts**. We will distinguish **text files**, **binary files**, formats such as **JSON, CSV, XML**, and specialized binary formats, connecting information representation, data structures, algorithms, operating systems, networks, and databases.

After this lesson, you can:

- Explain why **"text file" is not an absolute opposite of "binary data"** and why a filename extension does not determine content.
- Choose appropriate **character encodings**, handling of line endings, numbers, dates/times, and missing values.
- Read/write bytes or text safely in Python, avoiding Unicode errors, unclosed files, and loading oversized files into RAM.
- Design record formats with **schemas, versions, and compatibility rules**.
- Distinguish requirements for **human readability, interchangeability, compactness, random access, streaming, and error recoverability**.
- Understand the limits of `flush`, `fsync`, atomic file replacement, checksums, and backups.
- Recognize risks from untrusted data, deserialization, CSV formula injection, and path handling.

**Scope:** Examples are written mainly in Python and target typical Windows, Linux, and macOS environments. Exact behavior of filesystems, caches, durability, and permissions varies by OS, storage drive, filesystem, runtime, network, and configuration. Any procedure described here must be checked against your deployment environment's contract when handling critical data.

## 1. How Persistent Data Differs from Transient State in RAM

During execution, a program can create lists, dictionaries, and objects in RAM:

```python
visits = {"home": 42, "products": 17}
visits["home"] += 1
```

If the process exits without saving, a fresh startup has no automatic knowledge of the previous dictionary's contents. To preserve or share state, you need a **persistent storage mechanism**, such as:

- Files on a filesystem and storage device.
- A database managing records, indexes, and transactions.
- Object storage with its own APIs and durability policies.
- A log or message store configured to persist data.

**Persistent** does not mean "never lost." Data can be lost through drive failure, software bugs, bad writes, lost encryption keys, or user actions. Durability is a **conditional guarantee**, not a magical property of having a `.txt` extension.

### Three Separate Problems to Solve

| Problem | Question | Example |
| --- | --- | --- |
| **Representation** | Which bytes mean what? | UTF-8 JSON, 32-bit little-endian integer |
| **Storage/retrieval** | Where are bytes placed and how are they accessed? | File path, stream, filesystem API |
| **Durability/consistency** | After crashes, concurrent writes, or power loss, what remains? | `fsync`, transactions, atomic replace, backups |

A program can **serialize impeccably** yet lose data because it only wrote to a buffer; or **durably write** a malformed file. All three must be verified.

### Files, Databases, and Network Protocols

Files typically represent a named byte stream with metadata inside a filesystem. Databases add query models, indexes, transactions, and concurrency control. HTTP transmits bytes under a request/response protocol, while contents may be persisted to files or databases.

A JSON file can be sent in an HTTP body, placed in object storage, or read from disk by a process. **A data format alone does not dictate transport medium or durability.**

## 2. Common Foundation of Every File: Bits and Bytes

For most familiar file APIs, content is viewed as a sequence of **bytes**. One byte has 8 bits, representing 256 values from 0 to 255.

```text
Decimal byte:    65
Binary byte:     01000001
Hex byte:        0x41

Other bytes:
0x00 0xFF 0x0A 0x20 ...
```

The byte sequence `41 42 43` in hexadecimal can be interpreted as the characters `ABC` in ASCII/UTF-8, yet it could equally be part of a header or pixel values in another format. **Meaning comes from convention, not from the bytes themselves.**

### Same Bytes, Multiple Interpretations

Suppose we have two bytes:

```text
01 00    (hex)
```

Possible meanings:

- Two 8-bit integers: `1` and `0`.
- One 16-bit **little-endian** integer equal to `1`.
- One 16-bit **big-endian** integer equal to `256`.
- Two bytes belonging to a header/flag structure.

Without knowing the **schema, field sizes, endianness, and value types**, we cannot deduce a single unique decoding.

### Hexdumps for Inspecting Data

In Python:

```python
raw = b"ABC\n"
print(raw.hex())          # 4142430a
print(list(raw))          # [65, 66, 67, 10]
print(len(raw))           # 4 bytes
```

When analyzing an unfamiliar file, inspecting the leading bytes in hexadecimal is often more useful than forcing it open in an editor and guessing the encoding. Still, **a file signature does not prove a file is safe** or completely valid.

## 3. Text Files vs. Binary Files: How to Distinguish Them?

Every ordinary file on a computer holds bytes. A **text file** is one whose contents are organized to be interpreted as **characters** under some encoding and formatting rules. A **binary file** is generally understood as a file holding byte structures not meant for direct display as plain text, or requiring decoding under a specialized binary layout.

Examples:

| File | Logical content | Primary interpretation |
| --- | --- | --- |
| `notes.txt` | Lines of text | Specified UTF-8/encoding |
| `settings.json` | Objects, arrays, numbers, strings | JSON text + encoding |
| `prices.csv` | Rows and columns | CSV dialect + encoding + application schema |
| `image.png` | Headers, chunks, compressed data | PNG binary format |
| `archive.zip` | File entries, metadata, compressed data | ZIP binary format |
| `record.bin` | Length/value fields per internal protocol | Defined binary schema |

### Text Data Is Also Bytes

The letter `A` encodes in UTF-8 as a single byte `41`; the letter `ộ` typically needs **multiple UTF-8 bytes**. An editor displays characters only because it decodes those bytes and applies fonts/Unicode rules.

### Binary Files Can Still Contain Text Segments

A PNG file can contain text metadata. An executable can contain error message strings. Finding the word `hello` in a hexdump **does not turn the entire file into a text file**.

### File Extensions Are Not Format Validation

Renaming `photo.png` to `photo.txt` does not convert image contents into text. Extensions are merely hints for users and software. To identify formats, use **protocols, magic bytes, schemas, or appropriate parsers**, never trusting a sender-supplied extension alone.

### API Text Mode and Binary Mode Differ from Disk File Types

In Python, opening `"r"`/`"w"` returns a **text** stream with decoding/encoding and optional newline translation; opening `"rb"`/`"wb"` returns a **bytes** stream. This reflects how the API processes contents, not two physically different file kinds on disk.

## 4. Character Encoding: Unicode, UTF-8, UTF-16, and ASCII

**Unicode** defines code points and many text-processing rules. An **encoding** defines how characters/code points are represented as bytes. The two concepts differ:

- Logical characters/string: `"Cà phê"`.
- UTF-8 byte sequence: the result of encoding that string.
- Font/glyph: the visual shapes users see; not byte data or code points.

### UTF-8 Has Variable Length

UTF-8 uses **1 to 4 bytes per Unicode scalar value**:

- Basic ASCII: 1 byte, e.g. `A`.
- Many accented characters: 2–3 bytes.
- Many emojis: 4 bytes for code points outside the BMP; a rendered emoji may consist of multiple code points.

```python
samples = ["A", "é", "ộ", "😀"]
for value in samples:
    raw = value.encode("utf-8")
    print(repr(value), len(value), len(raw), raw.hex())
```

`len(str)` in Python counts **code points** under Python's standard string model, not bytes and not necessarily the *grapheme clusters* a user perceives as a single "character."

### ASCII and UTF-8

Basic ASCII characters encode to the **same bytes** in UTF-8. Therefore ASCII-only files generally decode cleanly as UTF-8. However, a file encoded in a legacy encoding like Windows-1252 or a local codepage will **not necessarily** decode successfully or produce accurate text under UTF-8.

### UTF-16 and Byte Order

UTF-16 uses 16-bit code units, and some code points require a **surrogate pair**. When serialized to bytes, you must know the byte order (little/big endian) or the BOM/convention in use.

If an API accepts `encoding="utf-16"`, the runtime may handle BOMs by its own rules. Do not assume `utf-16-le` and `utf-16` store BOM metadata identically across all libraries.

### BOM: Byte Order Mark

Some text files begin with a **Byte Order Mark (BOM)**. For UTF-8, the BOM is commonly the byte sequence `EF BB BF`; UTF-8 **does not need a BOM to determine byte order**, yet some tools still emit it.

```python
raw = b"\xef\xbb\xbfname,age\n"
print(raw.decode("utf-8").startswith("\ufeff"))  # True
print(raw.decode("utf-8-sig"))                    # 'name,age\\n'
```

`utf-8-sig` in Python strips a leading BOM during decoding. Choose this when the **source contract** allows BOMs rather than blindly stripping the first three bytes of every file regardless of content.

## 5. Encoding/Decoding and Common Errors

Two core operations:

\[
\mathrm{encode}:\ \text{character string}\longrightarrow\text{byte sequence},
\]
\[
\mathrm{decode}:\ \text{byte sequence}\longrightarrow\text{character string}.
\]

```python
message = "Xin chào"
raw = message.encode("utf-8")
restored = raw.decode("utf-8")
assert restored == message
```

Crucial requirements are **matching encode/decode rules** and valid input bytes. Mixing rules arbitrarily can fail or yield wrong characters.

### Decode Error Example

```python
raw = b"\xff"
try:
    print(raw.decode("utf-8"))
except UnicodeDecodeError:
    print("Invalid byte in UTF-8")
```

The right fix is usually knowing the **true source encoding** or treating the data as **binary**. Avoid defaulting to `errors="ignore"`, which silently drops bytes/characters and can corrupt identifiers, signatures, or business text.

### Error-Handling Policies

| Policy | Meaning | Risk |
| --- | --- | --- |
| `strict` | Raises error on invalid data | Requires explicit error handling |
| `replace` | Substitutes undecodable parts with a replacement character | May lose original information |
| `ignore` | Drops invalid parts | Silent data loss |
| `backslashreplace` or other policies | Displays/writes escape sequences per rules | No longer matches original text accurately |

When data must be **lossless**, preserve raw bytes for investigation instead of silently altering errors.

### Mojibake

If UTF-8 bytes are mistakenly decoded using another codepage, users see garbled text like `"CafÃ©"` instead of `"Café"`. This is an **encoding mismatch**, not because the source text "doesn't support Unicode."

**Practical convention:** for new text files controlled by your application, pick a single explicit encoding such as UTF-8, document it in the contract, and apply it consistently on reads and writes.

## 6. Text Lines, Newline Characters, and Portability

Text can be organized into **lines**. Yet how line boundaries are represented is a convention, not something directly seen in glyphs:

| Convention | UTF-8/ASCII bytes | Name |
| --- | --- | --- |
| `\n` | `0A` | LF (Line Feed) |
| `\r\n` | `0D 0A` | CRLF |
| `\r` | `0D` | CR |

In practice, Unix/Linux commonly uses LF while Windows traditionally uses CRLF for many text files; exchanged data from multiple sources may mix conventions. Languages and libraries may also **translate newlines in text mode**.

### Universal Newlines in Python

```python
raw = b"first\r\nsecond\nthird\r"
text = raw.decode("utf-8")
print(repr(text))
# 'first\\r\\nsecond\\nthird\\r' in repr output
```

When using `open(..., newline=None)` in text mode, Python enables **universal newlines** on reads: common line endings are recognized and normalized to `\n`. To preserve original bytes untouched, read in **binary mode**.

### Files Without a Trailing Newline

```text
alpha\n
beta
```

A text file can legitimately end right after `beta` without a final LF. Line-based parsers should handle both cases. In many toolchains, **ending files with a trailing LF** keeps concatenations and diffs clean, though that is a convention rather than a law.

### Newlines Inside a CSV Field

A logical CSV record does not always match a single physical line in the file. A quoted field may **contain newlines**:

```csv
name,notes
Lan,"Line 1
Line 2"
```

Hence never assume `for line in file: line.split(",")` is a valid CSV parser.

## 7. Filenames, Paths, and Metadata Are Not File Contents

A file has several facets:

- **Byte contents** read/written by the application.
- **Name/path** locating the object through a filesystem namespace.
- **Metadata:** size, timestamps, permissions, owner, attributes, hard links pointing to the file.

The path `data/report.json` is a **lookup location within a working context**, not a required part of the JSON bytes stored inside.

### Relative and Absolute Paths

```python
from pathlib import Path

relative = Path("data") / "report.json"
absolute = Path("/srv/app/data/report.json")  # POSIX example.
```

`relative` depends on the process's **working directory**. A program launched from an IDE may read `data/report.json` cleanly yet fail with "not found" under a service manager running from a different directory.

### A Filename Does Not Guarantee Format

Renaming `report.json` to `report.bin` does not change bytes. Conversely, a user-uploaded `.json` file may hold corrupt data, an oversized payload, or non-JSON content. **Parsers and validation**, not extensions, determine whether a file is understandable.

### Permissions Affect Outcomes

A process needs appropriate permissions on the file **and** traversal permissions along ancestor directories. Having the right path does not guarantee the kernel permits reading or writing. Likewise, data uploaded from the Internet should never be written directly to a client-controlled path without strict scoping.

### Open Files and Paths

Once a process opens a file, the OS may issue a **file descriptor/handle**. That descriptor points to an open OS resource rather than merely holding a path string. This explains why two processes can hold an open file simultaneously, or why a filename can be replaced while an existing process still reads via an old handle.

## 8. File Open Modes and Resource Lifecycles

In Python's `open`:

| Mode | Common meaning | Cases to watch |
| --- | --- | --- |
| `r` | Read text; file must exist | Encoding/newlines |
| `rb` | Read bytes; file must exist | No decoding |
| `w` | Create new or **truncate** file, then write text | Can destroy old contents immediately upon open |
| `wb` | Create/truncate, then write bytes | Exact bytes; consider durability |
| `a` | Append text; creates file if missing | Append is not automatically transactional across records |
| `x` | Create new text; fails if name exists | Useful to avoid overwriting existing names |
| `r+` | Read/write text, no truncation on open | In-place updates can leave partial files |
| `w+` | Read/write text, **truncates** on open | Do not use if preserving old contents |

Modes can take `b` or `t` per API. Exact semantics vary by platform and filesystem; for instance, **append** does not mean "multi-byte writes cannot interleave" across concurrent processes.

### Using Context Managers to Close Files

```python
from pathlib import Path

path = Path("message.txt")

with path.open("w", encoding="utf-8", newline="\n") as handle:
    handle.write("Xin chào\n")

with path.open("r", encoding="utf-8") as handle:
    print(handle.read())
```

`with` ensures the file closes when leaving the block, even on exceptions. Yet **closing a file successfully does not prove data is safe against power loss**. Flush/fsync/durability are analyzed separately below.

### Why Avoid `"w"` When You Only Want to Inspect?

`open("important.txt", "w")` can **empty the file immediately upon open** under text write mode's contract. That is a severe mistake even if the programmer never calls `write`.

### Closing Files and Error Handling

If a write throws an error, the context manager still tries to close the handle upon exit, yet it **does not automatically roll back** bytes already written. For critical data, write a valid temporary copy and replace the target name through an appropriate procedure.

## 9. Reading and Writing Text Files in Python

### Reading a Small File

```python
from pathlib import Path


def read_utf8(path: Path) -> str:
    return path.read_text(encoding="utf-8")
```

This is concise when **the file is known to be small** and you want the entire contents in memory. For multi-gigabyte files, `read_text()` allocates a huge string, spiking peak RAM and runtime.

### Writing Text with Explicit Encoding

```python
from pathlib import Path


def write_utf8(path: Path, value: str) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(value)
```

Note: this function **overwrites/truncates** the target file. It demonstrates encoding, not atomic updates or durability.

### Iterating Line by Line

```python
from pathlib import Path


def count_errors(path: Path) -> int:
    count = 0
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("ERROR "):
                count += 1
    return count
```

For an `N`-line file, this checks each line; processing cost scales with input size. Application RAM need not hold the **entire file**, though it still depends on longest line length and buffering. An abnormal 100 MB single line can still allocate a massive string despite streaming line by line.

### Never "Fix" Encoding Lossily

```python
# Only use replace when the business accepts non-recoverable content.
with open("legacy.txt", "r", encoding="utf-8", errors="replace") as f:
    readable_preview = f.read(200)
```

As a **diagnostic preview**, this can be reasonable. Overwriting the source file with replaced characters causes irrecoverable data loss.

## 10. Byte Streams and Working with Binary Files

When opening in `rb`/`wb` mode, Python handles data as `bytes` without automatic text decoding:

```python
from pathlib import Path

payload = bytes([0, 1, 2, 255])
Path("sample.bin").write_bytes(payload)

restored = Path("sample.bin").read_bytes()
assert restored == payload
assert restored.hex() == "000102ff"
```

### `bytes` and `str` Are Distinct

```python
text = "A"
raw = b"A"

assert text == "A"
assert raw == bytes([65])
assert isinstance(text, str)
assert isinstance(raw, bytes)
```

`bytes` is a sequence of byte values; `str` is a sequence of Unicode characters in Python semantics. Bridging them requires **encoding/decoding**; they cannot be concatenated or compared interchangeably.

### Binary Mode Preserves Exact Bytes

When copying PNGs, PDFs, compressed archives, or ciphertext, never decode to UTF-8 and re-encode "for convenience." Decoding can raise errors or alter bytes. Instead of:

```python
# Wrong idea for arbitrary binary files:
# raw = input_path.read_text(encoding="utf-8")
# output_path.write_text(raw, encoding="utf-8")
```

use binary mode:

```python
from pathlib import Path


def copy_small_binary(source: Path, target: Path) -> None:
    target.write_bytes(source.read_bytes())
```

This example fits **small files** only and does not solve atomicity or concurrency. For large files, **stream in chunks**, shown next.

### Reading Files in Chunks

```python
def copy_streaming(source, target, chunk_size=1024 * 1024):
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    with open(source, "rb") as src, open(target, "wb") as dst:
        while True:
            block = src.read(chunk_size)
            if not block:
                break
            dst.write(block)
```

This function demonstrates **chunked copying**, not a complete backup tool: if `source` and `target` refer to the same file (or share a hard link/symlink), opening `target` with `"wb"` destroys the source; if the process dies midway, `target` holds a partial file. Production code should validate paths and use temp/atomic strategies.

## 11. Integers, Byte Order, and Binary Representation

Storing **integers** as bytes requires specifying:

1. **Width:** 8, 16, 32, 64 bits, or variable-length encoding.
2. **Signedness:** unsigned or signed.
3. **Endianness:** multi-byte ordering.
4. **Range:** how out-of-range values are handled.

### Little-Endian and Big-Endian

The number `0x12345678` takes 4 bytes:

```text
Big-endian:    12 34 56 78
Little-endian: 78 56 34 12
```

**Endianness does not reverse the bits within each byte**; it governs the byte order of a multi-byte value in the chosen representation.

In many network protocols, **network byte order** typically means **big-endian**, yet you must check each protocol's specification. Never rely on the host's native endianness to define an interchange format.

### Python Encode/Decode Example

```python
value = 0x12345678
big = value.to_bytes(4, byteorder="big", signed=False)
little = value.to_bytes(4, byteorder="little", signed=False)

assert big.hex() == "12345678"
assert little.hex() == "78563412"
assert int.from_bytes(big, "big") == value
assert int.from_bytes(little, "little") == value
```

Decoding `big` as little-endian still yields **a valid integer**, just **not the intended value**. This bug is insidious because it rarely raises an exception.

### Representing Negative Numbers

With a 16-bit **two's complement** signed integer, `-2` is represented as `0xFFFE`:

```python
raw = (-2).to_bytes(2, "big", signed=True)
assert raw == bytes.fromhex("fffe")
assert int.from_bytes(raw, "big", signed=True) == -2
assert int.from_bytes(raw, "big", signed=False) == 65534
```

**Same bytes, different meanings** if one side decodes signed and the other decodes unsigned.

### Alignment and Padding

C/C++ structs may include **padding/alignment** dictated by ABI and compiler. Never dump the raw memory bytes of an in-memory struct directly to disk and treat it as a durable, cross-architecture or cross-compiler format.

A sound interchange format defines **field widths, byte order, valid ranges, and layout** independently of internal process memory.

## 12. Defining a Binary Record with `struct`

Suppose a temperature sensor sends records containing:

- **sensor_id:** unsigned 16-bit integer.
- **temperature_milli_c:** signed 32-bit integer expressing **millidegrees Celsius**.
- **quality:** one unsigned byte.

Choose **big-endian** format with no padding:

```text
Offset  Size   Field
0       2      sensor_id (uint16 BE)
2       4      temperature_milli_c (int32 BE)
6       1      quality (uint8)
Total:  7 bytes
```

### Packing and Unpacking in Python

```python
import struct

FORMAT = "!HiB"
RECORD_SIZE = struct.calcsize(FORMAT)
assert RECORD_SIZE == 7

encoded = struct.pack(FORMAT, 17, 23500, 1)
sensor_id, temperature_milli_c, quality = struct.unpack(FORMAT, encoded)

assert sensor_id == 17
assert temperature_milli_c == 23500
assert quality == 1
assert temperature_milli_c / 1000 == 23.5
```

In the format string, `!` selects **network/big-endian, standard sizes, and no native alignment**; `H` is 2-byte unsigned short, `i` is 4-byte signed int, and `B` is 1-byte unsigned char per the `struct` module specification.

### Why Not Always Send Floating-Point Numbers Directly?

Floating-point numbers carry representation and arithmetic limits. For monetary values, **integers in minor units** are usually required. For sensors, storing millidegrees simplifies precision conventions and avoids decimal rounding disagreements.

Even so, choosing `int32 milli_c` requires defining a **valid range** and sensor-error encoding; fixed-point does not suit every measurement problem.

### Checking Length Before Decoding

```python
def decode_sensor_record(raw: bytes) -> tuple[int, int, int]:
    if len(raw) != RECORD_SIZE:
        raise ValueError("Invalid record size")
    sensor_id, milli_c, quality = struct.unpack(FORMAT, raw)
    if quality not in {0, 1}:
        raise ValueError("Invalid record quality")
    return sensor_id, milli_c, quality
```

Checking size alone **does not prove** data truly came from an authorized sensor; authenticating origin and integrity against tampering requires proper security mechanisms.

## 13. Binary File Format: Magic Bytes, Version, and Length

If a binary file spans multiple software versions, writing just a sequence of records may be insufficient. Readers need to know:

- **Is this the right file type?**
- **Which format version is used?**
- **How many bytes/records exist?**
- **Is the file truncated or corrupted?**
- **Which fields are required or optional?**

### Illustrative Header Layout

```text
Offset   Size   Meaning
0        4      Magic ASCII: "SNSR"
4        1      Version: 1
5        1      Flags: 0 (unused)
6        4      Record count, uint32 big-endian
10       ...    Exactly count records, 7 bytes each
```

Ideal total size:

\[
S=10+7N\ \text{bytes}
\]

with `N` records and no other metadata/trailers.

### Simple Encoder/Decoder

```python
import struct

MAGIC = b"SNSR"
VERSION = 1
HEADER_FMT = "!4sBBI"
RECORD_FMT = "!HiB"
HEADER_SIZE = struct.calcsize(HEADER_FMT)   # 10
ITEM_SIZE = struct.calcsize(RECORD_FMT)     # 7
MAX_RECORDS = 100_000


def encode_records(records: list[tuple[int, int, int]]) -> bytes:
    if len(records) > MAX_RECORDS:
        raise ValueError("Too many records")

    chunks = [struct.pack(HEADER_FMT, MAGIC, VERSION, 0, len(records))]
    for sensor_id, temp_milli, quality in records:
        if quality not in (0, 1):
            raise ValueError("quality must be 0 or 1")
        chunks.append(struct.pack(RECORD_FMT, sensor_id, temp_milli, quality))
    return b"".join(chunks)


def decode_records(raw: bytes) -> list[tuple[int, int, int]]:
    if len(raw) < HEADER_SIZE:
        raise ValueError("Truncated header")

    magic, version, flags, count = struct.unpack(
        HEADER_FMT, raw[:HEADER_SIZE]
    )
    if magic != MAGIC or version != VERSION or flags != 0:
        raise ValueError("Unsupported file type or version/flags")
    if count > MAX_RECORDS:
        raise ValueError("Record limit exceeded")
    expected = HEADER_SIZE + count * ITEM_SIZE
    if len(raw) != expected:
        raise ValueError("File size does not match header")

    records = []
    for i in range(count):
        start = HEADER_SIZE + i * ITEM_SIZE
        records.append(
            struct.unpack(RECORD_FMT, raw[start:start + ITEM_SIZE])
        )
    return records


sample = [(17, 23500, 1), (18, -500, 0)]
assert decode_records(encode_records(sample)) == sample
```

This is a small **educational** format example, not an optimal binary log design. Because it returns `bytes` and `list`, RAM scales with data size; large files should use **streaming** and enforce bounds before allocating.

### Limits of Magic Bytes

The magic `SNSR` lets parsers spot obvious wrong file types, yet **the first four bytes can be forged**. A file with a valid header can still hold bad records, out-of-range business values, or attacker-controlled payloads.

### Why Include a Version Field?

When future records add fields, older software must know whether it can parse the file or must reject it. An explicit version avoids silently reading at the wrong offsets and extracting "plausible-looking garbage."

## 14. What Are Serialization and Deserialization?

**Serialization** converts logical state such as dicts, objects, or records into a storable/transmittable representation. **Deserialization** reads that representation to reconstruct data under a contract:

```mermaid
flowchart LR
    A["Data in program"] --> B["Serializer + schema"]
    B --> C["Bytes in file or network"]
    C --> D["Deserializer + validation"]
    D --> E["Data in another program/run"]
```

A good serializer **does not necessarily** restore an entire live object:

- An open file handle normally cannot be restored meaningfully via an old descriptor integer.
- Locks/threads/tasks carry OS-bound lifecycles and semantics.
- Python objects can have aliasing, cycles, and external references.
- Data structures may contain cached fields better recomputed.

In data interchange, prefer **DTOs (data transfer objects)**: explicit representations listing allowed exported fields rather than "dumping all object memory."

### Serialization Differs from Compression

- **Serialization:** defines byte **structure and meaning**.
- **Compression:** re-encodes data to reduce size where effective.
- **Encryption:** transforms data cryptographically to protect confidentiality.
- **Encoding:** may refer to converting data to another representation, such as text to UTF-8 or binary to Base64.

For instance, "JSON → UTF-8 → gzip → encryption" layers multiple transformations under **separate contracts**. Reordering them or mis-decoding renders data unreadable.

### A Byte Copy Is Not Automatically a Consistent Business Copy

Copying a JSON file produces a byte copy at that moment; yet if the source file is actively being modified, the copy may not capture a **consistent snapshot**. Mutating data requires clear write/locking/transactional protocols.

## 15. JSON: A Ubiquitous Text Interchange Format

**JSON (JavaScript Object Notation)** represents data using a small set of structured types:

- Object: **name–value** pairs.
- Array: ordered list.
- String.
- Number.
- Boolean `true`/`false`.
- `null`.

```json
{
  "order_id": "OD-204",
  "currency": "VND",
  "lines": [
    {"sku": "BOOK", "quantity": 2, "price_minor": 25000},
    {"sku": "PEN", "quantity": 3, "price_minor": 10000}
  ],
  "paid": false,
  "coupon": null
}
```

JSON exchanges smoothly across languages and supports nesting. Yet **JSON does not define business schemas by itself**: readers still need to know whether `quantity` must be a positive integer, which values `currency` allows, and how `coupon: null` differs from an omitted field.

### Reading/Writing JSON in Python with Proper Encoding

```python
import json
from pathlib import Path

order = {
    "order_id": "OD-204",
    "customer_name": "Hà",
    "paid": False,
    "lines": [{"sku": "BOOK", "quantity": 2}],
}

path = Path("order.json")
with path.open("w", encoding="utf-8", newline="\n") as handle:
    json.dump(order, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

with path.open("r", encoding="utf-8") as handle:
    restored = json.load(handle)

assert restored == order
```

`ensure_ascii=False` lets humans read accented characters directly in UTF-8 files instead of long Unicode escape sequences. `indent=2` aids human inspection while enlarging files compared to compact JSON.

### Standard JSON Has No Comments

```text
// comments like this are not part of standard JSON
{ "enabled": true }
```

Some tools support JSON with comments or JSON5, which are **separate dialects/formats** or extensions. Never send commented files to a standard JSON parser expecting universal acceptance.

### JSON Lacks Dedicated Integer/Timestamp/Currency Types

JSON has a syntactic `number` type, yet **receiving languages** may map numbers differently. JSON also has no native datetime, bytes, set, or tuple types. Specify them via **schemas and conventions**, such as ISO 8601 strings, integer minor currency units, explicitly documented Base64 strings, or typed objects.

## 16. Limits Requiring Explicit Design When Using JSON

### Large Numbers Across Languages

JavaScript typically uses `Number` based on IEEE 754 binary64; integers are represented **contiguously and exactly** only within:

\[
-(2^{53}-1)\le n\le 2^{53}-1.
\]

For example, a numeric ID beyond that bound emitted as a JSON number can be rounded when the receiver parses it into a JavaScript `Number`:

```javascript
const value = JSON.parse('{"id":9007199254740993}');
console.log(value.id); // 9007199254740992 in standard JS Number environments
```

If an ID serves only as an identifier rather than arithmetic, **strings** are often safer:

```json
{"id": "9007199254740993"}
```

Do not assume every large JSON number loses precision in all languages: Python's `int` has arbitrary precision within resource limits, yet **cross-language contracts** must account for every receiver.

### NaN and Infinity

Standard JSON has no `NaN`, `Infinity`, or `-Infinity` literals. Python's `json.dumps` emits them by default in non-strict mode:

```python
import json
import math

try:
    json.dumps({"measure": math.nan}, allow_nan=False)
except ValueError:
    print("NaN is invalid in standard JSON")
```

**When exchanging across systems**, pass `allow_nan=False` or validate properly to avoid emitting non-standard JSON. Whether NaN becomes `null` or causes rejection must be defined by business rules.

### Money and Decimals

`0.1 + 0.2` in binary floating point may not equal exact `0.3`. For money:

```json
{"currency": "USD", "amount_minor": 1999}
```

the meaning of `amount_minor=1999` must be defined per the **currency/contract's minor unit**. Not every currency uses two decimal places; never assume every `minor` unit equals 1/100 of the major unit.

### Missing Fields Differ from `null`

Two objects:

```json
{"nickname": null}
```

and

```json
{}
```

do not necessarily mean the same thing. A partial-update API might treat **missing field = leave unchanged** and **`null` = clear value**, or follow another convention. State this explicitly in the schema rather than guessing.

### Duplicate Keys

A JSON object might contain text like:

```json
{"role": "user", "role": "admin"}
```

Parsers handle duplicate keys differently; many keep the last value. For security-sensitive inputs, **detect and reject duplicate keys** when the contract requires unique keys.

Detection example in Python:

```python
import json


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


json.loads('{"ok":true}', object_pairs_hook=no_duplicate_keys)
```

This checks duplicate keys across decoded objects; you still need size limits, depth limits, and schema validation.

### Key Ordering

Do not attach business semantics to member order inside a JSON object unless the contract specifies it. If you need to **hash or digitally sign** JSON contents, define **canonicalization** or sign the exact agreed-upon bytes rather than assuming two serializers emit identical byte output.

## 17. CSV: Tabular Data with Non-Obvious Details

**CSV (Comma-Separated Values)** usually represents rows of separated fields, though many dialects exist:

- Delimiters `,`, `;`, or tabs.
- Quoting `"` and escaping rules.
- Presence or absence of a header row.
- Encoding and newline styles.
- Representation of empty cells, `null`, numbers, dates/times, and decimal separators.

```csv
order_id,name,quantity,notes
OD-1,Lan,2,Normal
OD-2,"Minh, An",1,"Note with comma"
OD-3,Hà,3,"Line one
Line two"
```

A CSV field can contain **commas, quotes, or newlines** when properly quoted under a dialect. Hence **`split(",")` is not a general CSV parser**.

### Reading CSV with Python's Standard Module

```python
import csv

with open("orders.csv", "r", encoding="utf-8", newline="") as handle:
    reader = csv.DictReader(handle)
    for row in reader:
        quantity = int(row["quantity"])
        print(row["order_id"], quantity)
```

`newline=""` is recommended with Python's `csv` module so the module handles newlines per dialect without unwanted translation by the text layer. `DictReader` returns cell values as **strings** by default; casting and validation are the application's responsibility.

### Writing CSV with Proper Quoting

```python
import csv

rows = [
    {"id": "OD-1", "name": "Hà", "notes": 'Say "important"'},
    {"id": "OD-2", "name": "Lan, An", "notes": "Two lines\nNote"},
]

with open("export.csv", "w", encoding="utf-8", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=["id", "name", "notes"])
    writer.writeheader()
    writer.writerows(rows)
```

The CSV writer handles quoting. The output file may span multiple **physical lines** for a record whose `notes` field contains a newline, yet a CSV parser reads record boundaries accurately per dialect.

### CSV Lacks Self-Describing Data Types

The string `"00123"` may be a **postal code or item code** needing leading zeros preserved, not the number 123. If a spreadsheet tool auto-infers types, data can be corrupted on import.

Similarly, is `"2026-01-02"` a date, string, or ID? Is `"1,25"` a locale-formatted decimal or two fields? **Define schemas and dialects explicitly** instead of letting importers guess.

### CSV Formula Injection

When opening CSV in some spreadsheet applications, cells starting with characters like `=`, `+`, `-`, or `@` may be evaluated as **formulas** depending on software/settings. If exported rows contain **values supplied by untrusted users**, unintended formulas can run.

For example, user-entered name:

```text
=1+1
```

Do not export such values blindly assuming they will always render as plain text. Adopt an **escaping/sanitization policy tailored to the target spreadsheet software**, or export a workbook format with explicit text cell types when appropriate; avoid mutating business data in the authoritative store merely to fix one display medium.

### When to Choose CSV?

CSV fits **flat tables**, spreadsheet tools, and batch pipelines with clear dialects. It fits poorly when naturally modeling **nested objects, arrays, rich types, or many-to-many relationships**, unless paired with relational tables and external schemas.

## 18. XML: Hierarchical Structure, Attributes, and Namespaces

**XML (Extensible Markup Language)** represents tree-structured data using elements, attributes, and text:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order id="OD-1">
  <customer>Hà</customer>
  <lines>
    <line sku="BOOK" quantity="2"/>
    <line sku="PEN" quantity="3"/>
  </lines>
</order>
```

XML offers features such as **namespaces, schemas, attributes, mixed content, and processing instructions** depending on use cases. It appears commonly in documents, configs, enterprise systems, and XML-ecosystem protocols.

### Elements and Attributes Carry No Default Business Semantics

In the example, `quantity="2"` begins as **attribute text**. The contract/schema must state it is a positive integer. An XML parser can confirm well-formed syntax while still accepting a semantically nonsensical order.

### Namespaces

Two teams might both use `<id>` elements with different meanings. XML namespaces disambiguate names via namespace URIs, for example:

```xml
<root xmlns:pay="urn:example:payments">
  <pay:id>PAY-1</pay:id>
</root>
```

The prefix `pay` is mapped to a namespace URI; never treat the prefix letters themselves as a unique identity.

### XML and Parser Security

XML includes features for **entities and external resources**. With untrusted XML, enabling external entity or external resource resolution improperly exposes **XXE (XML External Entity)** risks, unintended content inclusion, or resource exhaustion.

When accepting XML over a network, configure libraries/parsers to **disable external entities/DTDs/network access**, enforce size/depth limits, and validate against schemas.

### JSON or XML?

JSON is typically concise for object/array APIs; XML excels in ecosystems needing **rich markup, namespaces, mixed-content documents, or XML schemas**. Never decide solely from "JSON is newer than XML": **interparty contracts and existing tooling** decide.

## 19. YAML, TOML, INI: Configuration Formats and Limits

Not every text file needs to be JSON. Programs also commonly read:

- **YAML:** mapping/sequence structures with convenient config syntax, yet tricky rules around typing, anchors/aliases, and parsers.
- **TOML:** configuration syntax with tables, arrays, and explicit value types; popular in developer tooling.
- **INI:** simple section/key-value groups, though syntax/escaping/typing vary widely across implementations.

### Same Idea Illustrated

YAML:

```yaml
service:
  host: "127.0.0.1"
  port: 8080
  enabled: true
```

TOML:

```toml
[service]
host = "127.0.0.1"
port = 8080
enabled = true
```

INI (in a common dialect):

```ini
[service]
host = 127.0.0.1
port = 8080
enabled = true
```

These snippets **do not guarantee** all three parsers yield identical types. An INI parser may return all values as strings initially; YAML varies across typing/spec versions/parsers.

### Never Use Arbitrary-Object YAML Loaders on Untrusted Input

Some YAML libraries support special tags constructing arbitrary objects; **unsafe deserialization** is dangerous on untrusted input. With PyYAML, when only basic data types are needed, use `safe_load` instead of loaders that instantiate arbitrary objects:

```python
# Illustrated assuming PyYAML is installed:
import yaml

data = yaml.safe_load("enabled: true\nport: 8080\n")
assert data == {"enabled": True, "port": 8080}
```

`safe_load` restricts one class of dangerous mechanisms **without making input trustworthy**: you still need size, depth, alias, and schema validation suited to the source.

### Config Files Are Also Interfaces

Changing `timeout_seconds` to `timeout_ms` without version management causes older code to misread or ignore fields. Hence **configuration also requires schemas, validation, controlled changes, and rollback paths**.

## 20. NDJSON/JSON Lines: Multiple Records in One Stream

A standard JSON document may be one object or one array:

```json
[
  {"id": 1, "event": "login"},
  {"id": 2, "event": "logout"}
]
```

Appending another JSON object directly after that document usually **breaks single-document JSON validity**:

```text
{"id":1}{"id":2}
```

One option for record streams is **NDJSON (Newline Delimited JSON)** or JSON Lines per convention: each non-empty line holds **one JSON value** encoded as text and terminated by a newline.

```text
{"id":1,"event":"login"}
{"id":2,"event":"logout"}
{"id":3,"event":"purchase","amount_minor":3400}
```

### Why Is It Streaming-Friendly?

Readers can process line by line without parsing one gigantic array:

```python
import json
from pathlib import Path


def read_events(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue  # Only if the contract allows skipping blank lines.
            try:
                event = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Line {line_number} is not valid JSON"
                ) from error
            yield event
```

**Note:** skipping blank lines may fit one log pipeline, while a strict NDJSON dialect might forbid blank lines or impose other rules. Agree on this in the contract.

### Newlines Inside JSON Strings

When a JSON string contains logical newline characters, standard serializers **escape newlines** inside the string as `\n` in the JSON output; the record remains on one physical line.

```python
import json

value = {"message": "Line 1\nLine 2"}
encoded = json.dumps(value, ensure_ascii=False)
assert "\n" not in encoded  # Newlines inside fields are escaped.
```

### Partial Appends

If the program crashes mid-write while appending a record, the file can end with a **truncated final line**. Readers need a clear policy: reject the entire file, discard the incomplete trailing line within a verified recovery procedure, or track the last confirmed record offset.

**NDJSON makes appending/streaming convenient yet does not by itself provide transactions, exactly-once semantics, or durability.**

## 21. Binary Interchange Formats: CBOR, MessagePack, Protobuf, Avro

When data is large or exchanged frequently, text formats can introduce **size and parsing overhead**. Several binary formats address different needs:

| Format | Key idea | When worth considering |
| --- | --- | --- |
| **CBOR** | Binary typed representation not always needing external schemas for basic types | Systems needing compact/rich encoding, IoT protocols |
| **MessagePack** | JSON-like data structures in binary form | Lightweight object/array interchange in supporting ecosystems |
| **Protocol Buffers** | Binary format governed by message schemas with field numbers | RPCs, polyglot services, schema evolution |
| **Avro** | Data paired with schemas and schema-resolution rules | Distributed data pipelines, messaging, or block files |

These are **general characteristics**, not guarantees that format A is always smaller/faster than B. Size and speed depend on schemas, actual values, libraries, compression, and settings.

### Binary Does Not Mean "Schemaless"

Some binary formats self-describe basic types, while others require external schemas or field numbers:

- Protobuf readers need the **message schema** to interpret fields fully.
- Avro offers different ways to embed or supply schemas, typically relying on schemas to decode data.
- CBOR/MessagePack can decode many basic types without a separate schema file, yet **business semantics** must still be agreed upon.

### Protobuf and Field Numbers

In a conceptual Protobuf schema:

```protobuf
syntax = "proto3";

message SensorReading {
  uint32 sensor_id = 1;
  sint32 temperature_milli_c = 2;
  uint32 quality = 3;
}
```

Numbers `1`, `2`, `3` are **field numbers** used in encoding; they are not fixed byte offsets. Types and Protobuf wire rules govern representation. When evolving schemas, never reuse a deleted field number for a different meaning.

### Binary Formats Are Harder to Visual-Diff

With JSON, a Git diff highlights one changed field directly; with binary, developers usually need **decoding tools/schemas**. In exchange, certain workloads benefit from compact payloads and faster parsing. Evaluate your tooling and workload realistically.

## 22. Columnar Analytics Data: Parquet vs. CSV

For massive tables, formats like **Apache Parquet** organize data by **column** (with row-group/page structures and metadata) rather than writing plain text rows like CSV.

### Problem Example

A table has 100 million records:

```text
timestamp | sensor_id | temperature | location | debug_notes
```

A query only needs `temperature` and `timestamp`. With a columnar format, the engine can **read only those needed columns**, leveraging column-specific compression/encoding and metadata to reduce I/O under favorable conditions.

### No Format Is Optimal for Every Operation

| Need | CSV/row-oriented text | Parquet/columnar |
| --- | --- | --- |
| Human reading | Easy | Requires tools |
| Appending a single event | Convenient with NDJSON/CSV per contract | Not the ideal fit |
| Scanning a few columns over huge datasets | Often must parse unused fields | Saves I/O via column projection |
| Updating a single row in place | Not straightforward | Not a default strength either |
| Compressing many similar values | Tool-dependent | Designed for per-column compression/encoding |
| Explicit schema | Usually needs external schema | Richer embedded metadata/schema |

Parquet is a **storage format**, not a multi-writer transactional database, general-purpose row index, or user access-control system. Lakehouse systems add **metadata/transaction layers** to provide those capabilities.

### Row-Oriented vs. Column-Oriented Is an Access Trade-Off

Reading whole records favors row-oriented storage; summing one column across millions of rows favors columnar storage. This directly illustrates **data locality and I/O cost modeling** in computer science.

## 23. Schemas: The Contract Keeping Data Understandable Long Term

A **schema** specifies data structure and constraints, such as:

- Field names and types.
- Required vs. optional fields.
- Nullability.
- Value domains, units, and limits.
- Cross-field relationships.
- Versioning and compatibility policies.

### A Record Is More Than Names and Types

Suppose:

```json
{
  "sensor_id": "S-12",
  "timestamp": "2026-01-01T00:00:00Z",
  "temperature": 23.5
}
```

If one system interprets `temperature` in **°C** and another in **°F**, both parse the JSON without error yet compute wrong business outcomes. Good schemas use explicit names and docs—such as `temperature_c`—or valid unit fields.

### Three Layers of Validation

1. **Syntax:** is the input valid JSON/CSV/binary?
2. **Schema:** do fields, types, and bounds match?
3. **Business logic:** are cross-field invariants and caller permissions valid?

Valid JSON example:

```json
{"quantity": -10, "price_minor": 5000}
```

A JSON parser has no reason to reject `-10` merely because merchants disallow negative order quantities. **Business validation** must enforce that constraint.

### Illustrative JSON Schema

```json
{
  "type": "object",
  "properties": {
    "sku": {"type": "string", "minLength": 1},
    "quantity": {"type": "integer", "minimum": 1},
    "price_minor": {"type": "integer", "minimum": 0}
  },
  "required": ["sku", "quantity", "price_minor"],
  "additionalProperties": false
}
```

This is an illustrative **JSON Schema** document; calling `json.loads` does not run it automatically. You need a **schema validator** matching your chosen draft/spec plus additional business/authorization checks.

### Schemas Should Be Tracked Alongside Data

If a binary file records no version or schema ID, five years later nobody may know what `00 01 02` once meant. Store or reference an identifiable **schema/version**, together with units, encoding, and field definitions.

## 24. Evolving Schemas Without Breaking Old Readers

In distributed systems, producers and consumers rarely upgrade simultaneously. A new service may emit new fields while older consumers keep running.

### Compatibility Concepts

- **Backward compatibility:** new readers can read data written by old writers (under defined compatibility rules).
- **Forward compatibility:** old readers can read data written by new writers (within supported change rules).
- **Full compatibility:** both directions hold under the contract.

Terms vary across schema registries and protocols; always state clearly **"which reader version reads which writer version."**

### Example: Adding an Optional Field

Version 1:

```json
{"id": "S-1", "temperature_c": 23.5}
```

Version 2:

```json
{"id": "S-1", "temperature_c": 23.5, "quality": "good"}
```

If v1 readers **ignore unknown fields**, they can still read v2 data. But if v1 readers reject any field outside their schema, compatibility **does not hold**. Achieving backward/forward compatibility requires designing **producers, consumers, and validators** under unified rules.

### Changing Units Is a Semantic Change

Changing `temperature_c` to `temperature_f`—or keeping the name while changing units silently—is a **semantic breaking change** even though the `number` type stayed unchanged. Use a new field, migration, or explicit version.

### Renaming and Removing Fields

If old readers expect `customer_id` while new writers emit only `client_id`, old readers break or miss data. A transition path:

1. Add the new field while temporarily continuing to emit the old field.
2. Upgrade consumers to adopt the new convention.
3. Measure whether any producer/consumer still uses the old field.
4. Retire the old field per versioning and migration policy.

### Schema Evolution in Binary Formats

Formats like Protobuf and Avro provide schema-evolution mechanisms, yet **not every change** is safe. Changing field numbers, making incompatible type switches, altering default meanings, or reusing tags can cause severe bugs.

### Manage More Than Syntax

A syntactically valid file whose data was **migrated wrongly**—shifted timezones, altered currency units, or duplicated IDs—still corrupts the business. Versioning must pair with **value checks, logic tests, and recovery plans**.

## 25. Untrusted Data and Deserialization Risks

Any file arriving from the Internet or external users is **untrusted input**, regardless of `.json`, `.yaml`, `.png`, or archive extensions. Parsers may encounter inputs crafted to break rules or exhaust resources.

### Never Arbitrarily Deserialize Executable Objects

Some language-native serialization mechanisms can **reconstruct objects with code-execution behavior**, not merely decode passive data.

In Python, **`pickle` is unsafe on untrusted data**: unpickling attacker-controlled input can execute arbitrary unintended behavior. Never pass uploaded files or untrusted messages to `pickle.load` just because it seems "faster than JSON."

```python
import json

# Client-supplied data: parse a data format, never unpickle.
raw = '{"id":"R-12","quantity":2}'
record = json.loads(raw)
if not isinstance(record, dict):
    raise ValueError("JSON root must be an object")
```

A JSON parser **does not instantiate arbitrary Python code-executing objects like pickle**, yet JSON can still **exhaust RAM/CPU** via huge payloads or deep nesting; applications still need limits and validation.

### Size, Depth, and Element Count Limits

Systems accepting files should enforce limits on:

- Input byte size before parsing.
- Nesting depth.
- Record count, field count, and string length.
- Decompressed byte count.
- Processing time and CPU/RAM budgets.

A tiny compressed file can expand into massive data (**decompression bomb**). Never allocate buffers blindly from an unverified `length` field inside untrusted input.

### Paths Inside Archives

Archives can include entry paths like `../outside.txt` or absolute paths. Naive extraction that concatenates paths carelessly can write outside the intended folder (**path traversal**). Symlinks, hard links, and OS path resolution rules also matter.

Safe handling constrains target paths, validates entries, handles links carefully, and checks permissions for the environment. **Calling `Path.resolve()` once does not prevent all TOCTOU races** if another actor can alter directory layout during extraction.

### MIME Types and Extensions

File contents may disagree with `Content-Type` headers or filename extensions. Use proper parsers, input caps, and genuine data inspection. Never trust a client-supplied `image/png` string to declare a file harmless.

### Unintended Data Exposure During Serialization

`json.dumps(object.__dict__)` or automatic serializers can accidentally leak **passwords, access tokens, private emails, or internal state** into files, logs, or responses. Explicit DTOs listing **permitted export fields** constrain exposure far better than dumping all attributes.

## 26. Buffering and the Meaning of `write`, `flush`, `close`

When a program calls `write`, data can traverse several layers:

```mermaid
flowchart TB
    A["Application creates bytes"] --> B["Runtime/text encoder"]
    B --> C["Buffered I/O"]
    C --> D["Kernel page cache / filesystem"]
    D --> E["Device cache / controller"]
    E --> F["Nonvolatile storage"]
```

Not every system uses all these layers identically; some I/O bypasses caches, uses memory-mapped I/O, or talks to remote storage protocols. This diagram distinguishes **accepted by the API** from **durable after a crash**.

### `write`

A library-level `write` call may place bytes into a **user-space buffer** or ask the kernel to accept bytes, depending on stream buffering. It does not necessarily wait for the storage device to finish durable persistence.

### `flush`

Calling `flush` on a Python file object pushes buffered data from **Python's stream** down to the underlying layer. It **does not guarantee** OS cache pages or device caches have persisted to nonvolatile media.

### `close`

`close` ends the handle/stream lifecycle and normally flushes per rules; it can also raise errors. Yet "closed cleanly" is still not a universal guarantee of **durability across power loss** on every OS/filesystem.

### `fsync`

On supported systems, `os.fsync(fd)` requests synchronizing file state to storage under OS semantics. Achieving true **crash durability** for an update also requires understanding:

- Which data and metadata are synchronized.
- How faithfully the filesystem and device honor sync commands.
- Whether file creation/replacement also requires syncing the **directory**.
- Specific guarantees of networked or cloud storage.

Never treat `fsync` as making multi-file updates automatically atomic.

## 27. Safer File Writing: Temporary File Then Rename

This snippet:

```python
with open("config.json", "w", encoding="utf-8") as f:
    f.write(new_text)
```

can **truncate the old file immediately on open**, before writing finishes. If the process dies halfway, the file may be left empty or hold partial JSON.

A useful pattern on **filesystems supporting atomic rename/replace when preconditions hold**:

1. Write complete content to a **temporary file on the same filesystem/directory**.
2. Flush and sync the temporary file if durability is required.
3. Swap the target filename using an **atomic replace** call under the OS/filesystem contract.
4. If filename durability across crashes/power loss is needed, sync **directory** metadata per platform mechanisms.

### Python Example for POSIX-like Environments

```python
import json
import os
import tempfile
from pathlib import Path


def write_json_replace(path: Path, data: object) -> None:
    """Example replacing one JSON file; does not handle multiple competing writers."""
    path = Path(path)
    parent = path.parent
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp:
            temporary_path = Path(temp.name)
            json.dump(data, temp, ensure_ascii=False, indent=2, allow_nan=False)
            temp.write("\n")
            temp.flush()
            os.fsync(temp.fileno())

        os.replace(temporary_path, path)
        temporary_path = None

        # On some POSIX systems, syncing the directory strengthens
        # persistence guarantees for the directory entry.
        if hasattr(os, "O_DIRECTORY"):
            directory_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass
```

This is a **teaching pattern**, not a universal cross-platform API or transaction:

- `os.replace` behaves atomically under suitable conditions, typically requiring temp and target on the **same filesystem**; Windows imposes additional constraints around open handles and permissions.
- `O_DIRECTORY` and directory `fsync` are not identically supported or permitted on every OS/filesystem; the snippet above does not cover all exceptions or semantics.
- If a step after `os.replace` fails, **the target name has already been replaced** even though the function raises; distinguish pre-commit and post-commit errors.
- **Temporary file permissions** may differ from the original file; consider ACLs/ownership/metadata explicitly.
- Keep temp files inside controlled directories to avoid permission/path issues; validate untrusted data before writing.
- **Two concurrent writers** can both finish and let the later replace overwrite the earlier one. Atomic replace alone provides no version checking.
- Backups or recovery logs remain necessary if application logic writes **syntactically complete yet wrong contents**.

### Atomic Visibility Differs from Crash Durability

When atomic replace is supported, readers opening by path generally observe **either the old version or the new version**, never a half-written target file. Yet without appropriate syncing, that alone does not ensure the new version survives power loss.

**Replacing a single filename** also does not atomically update multiple files or a database record together.

## 28. Concurrent Writes: Lost Updates, Locks, and Version Checks

Suppose a JSON file stores:

```json
{"counter": 10}
```

Two processes both do:

1. Read `counter=10`.
2. Compute `counter=11`.
3. Write back to the file.

The final value can be **11 instead of 12**, even if both processes used safe atomic replace and wrote valid files. This is a **lost update**, distinct from a partial write.

### Solutions Depending on Environment

| Mechanism | What it solves | What it does not solve by itself |
| --- | --- | --- |
| Atomic replace | Readers avoid half-written target files under supported conditions | Two writers reading stale state concurrently |
| File lock / advisory lock | Coordinates cooperating processes | Uncooperative processes; cross-platform nuances |
| Optimistic concurrency / version | Detects changes since read | Requires atomic check-and-write |
| Transactional database | Multi-record updates with isolation/atomicity | Fixing broken business logic |
| Append-only log | Avoids certain in-place edits, keeps events | Append contention, truncated-tail recovery, compaction |

### Sound Design Needs Clear Ownership Rules

If multiple writers frequently update shared state needing strong correctness, **storing state in a database or single-owner service** is often simpler than rolling custom file-locking protocols. An append-only log likewise needs clear definitions for **record framing, commit boundaries, checksums, crash recovery, and multi-writer serialization**.

### Checksums Do Not Fix Lost Updates

A file overwritten with `{"counter":11}` is completely valid and passes checksums. Checksums verify **byte integrity**, not that both increment requests took effect.

## 29. Durability, Backups, and Post-Failure Consistency

Distinguish:

1. **File exists:** its name appears in the filesystem when inspected.
2. **File is valid:** parsers and schemas accept its bytes.
3. **File was written durably:** under system guarantees, contents synced as required.
4. **System is recoverable:** valid backups/logs/versions and a tested restore procedure exist.

### Do Not Confuse Save Success with Having Backups

If a program overwrites a file with wrong business data and `fsync` succeeds, **wrong data** is persisted very durably. You need **backups/version history** to restore earlier valid content.

### Backing Up Actively Changing Data

Copying application files while another process writes can yield an inconsistent snapshot. For databases, use **supported backup/transaction-log/snapshot protocols**; never copy arbitrary open DB files hoping for a valid backup.

### Verifying Backups

A reliable recovery strategy includes:

- Appropriate backup schedules and retention.
- Protection against unnecessary deletion permissions on backups.
- Checksums/hashes and source verification policies where needed.
- Periodic **restore tests** in an appropriate environment.
- Encryption and key management avoiding plaintext secrets in backups.

**An untested backup** is merely an assumption about recoverability.

## 30. Streaming, Buffering, and Complexity When Reading Files

Reading an entire file with `read_bytes()` is simple yet typically holds **all bytes in RAM**:

```python
raw = open("events.log", "rb").read()  # Example; always close files properly in production.
```

For an `N`-byte file, the read buffer costs **`O(N)` memory** in the simple model, before parser and object overhead. For huge files, this becomes a severe bottleneck.

### Chunked Streaming

```python
from pathlib import Path


def count_bytes(path: Path, block_size: int = 64 * 1024) -> int:
    if block_size <= 0:
        raise ValueError("block_size must be positive")
    total = 0
    with path.open("rb") as handle:
        while True:
            block = handle.read(block_size)
            if not block:
                return total
            total += len(block)
```

This function holds only **one active chunk buffer**, so application chunk memory stays roughly `O(B)` for `B = block_size`, independent of total file size. Time complexity still scans every byte, at least `Ω(N)` when reading the full file.

### Block Size Trade-Offs

If blocks are tiny (e.g., 1 byte):

- API call counts explode.
- Loop and function-call overhead dominates.

If blocks are huge:

- Fewer calls yet higher transient RAM usage.
- Can reduce pipeline responsiveness or cause latency spikes.

Blocks of 64 KiB or 1 MiB are typical **starting points to benchmark**, not universal optima.

### Buffered I/O Changes System-Call Counts

Calling `read(100)` in Python does not necessarily issue one `read(100)` syscall. `BufferedReader` may prefetch a larger block and serve subsequent small reads from its buffer.

### Separate CPU Time from I/O Time

Parsing a 10 GB CSV can be bottlenecked by:

- Storage device / page cache.
- UTF-8 decoding and quote parsing.
- Allocating vast numbers of string objects.
- Validation or type conversion.
- Writing the output format.

Measure **wall-clock time, CPU time, peak RAM, bytes read/written, record counts, and sustained throughput** instead of guessing from code brevity.

### When Random Access Is Needed

Variable-length text formats like CSV/JSON/UTF-8 generally do not let you compute "where is the millionth record" via `index * record_size`. Some binary files with **fixed-size records** or **offset indexes** support direct seeking, though headers, alignment, and consistency still require management.

## 31. Compression, Integrity Checks, Encryption, and Signatures

A file can be stored/transmitted through layered transformations:

```text
Logical data
  -> Serialize per schema (e.g., UTF-8 JSON)
  -> Compress (e.g., gzip) if beneficial
  -> Encrypt (if protecting confidentiality)
  -> Write to file / send over network
```

On reads, the system must **reverse those layers** with matching tools and metadata. Exact ordering and metadata belong in an **explicit container format or protocol**, not raw undocumented byte blobs.

### Compression

Compression shrinks size when data contains exploitable patterns/redundancy. Text logs often compress well; already-compressed JPEGs or random data barely shrink.

Example:

```python
import gzip
from pathlib import Path

text = ("log event\n" * 1000).encode("utf-8")
compressed = gzip.compress(text)
Path("events.gz").write_bytes(compressed)

restored = gzip.decompress(Path("events.gz").read_bytes())
assert restored == text
```

A gzip file is **binary** even when compressing text. It carries format headers, compressed payload, and trailer checksums/metadata.

### Checksums and Hashes

To detect unintended differences, compute a hash:

```python
import hashlib
from pathlib import Path


def sha256_of_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
```

Hashes verify content integrity against a digest **obtained from a trusted source**. If an attacker can modify both the file and an adjacent checksum file, matching the attacker-provided checksum **does not authenticate the origin**.

### Digital Signatures and Authenticated Encryption

- **Digital signatures** verify data issued by a valid signing key under a matching cryptographic protocol.
- **Authenticated encryption** protects both confidentiality and integrity of ciphertext when nonces, keys, and rules are handled properly.
- **TLS** secures transport between authenticated endpoints; it does not ensure files stored on the receiving machine have safe permissions.

Never invent custom "XOR encryption" or ad hoc security formats lacking established standards, review, and key management.

### Compression Is Also a Resource Risk

A 1 MB archive can decompress to gigabytes. Software handling untrusted archives must **cap decompressed output size**, not just input file size.

## 32. Choosing Formats by Requirements, Not Habit

No single format is best for **every kind of data**. Start from requirements rather than asking which format is "most modern."

### Selection Matrix

| Use case | Reasonable candidates to evaluate | Questions to confirm |
| --- | --- | --- |
| Human-editable user notes | UTF-8 text/Markdown | Encoding, line endings, concurrency |
| Application configuration | JSON, TOML, YAML, or platform format | Comments, schemas, secrets, atomic updates |
| Tabular exports for spreadsheets | CSV/TSV or XLSX | Dialect, Unicode, cell types, formula injection |
| General API requests/responses | UTF-8 JSON | Validation, large ints, nulls, versioning |
| Append/stream event logs | NDJSON, binary records, event store | Partial records, rotation, retention, ordering |
| Polyglot RPCs | Protobuf/Avro/CBOR/JSON | Schemas, versioning, codegen, size |
| Bandwidth/CPU-constrained sensors | Fixed binary schema, CBOR, Protobuf | Value ranges, endianness, schema IDs, power |
| Columnar analytics on large datasets | Parquet or columnar formats | Projection, compression, schemas, transaction layer |
| Images/audio/video | Standard binary media formats | Codecs, metadata, size, permissions/streaming |
| Multi-writer relational data | Transactional database | Consistency, indexes, backups, access control |

### Six Comparison Dimensions

1. **Human readability/editability:** text is usually easier than binary.
2. **Size and speed:** depends on payloads, schemas, compression, and implementations.
3. **Version extensibility:** schemas, field IDs, and evolution strategies.
4. **Access pattern:** full read, streaming, append, random access, column scans.
5. **Ecosystem compatibility:** can existing tools and consumers read it?
6. **Correctness and security:** parsers, validation, limits, transactions, permissions, durability.

### When Is JSON Not Enough?

Updating a **small field inside a massive JSON file** may force reading, parsing, and re-serializing the entire file depending on structure. When systems need concurrent writers, keyed lookups, transactions, and version control, moving to a **database** usually beats building a "mini database inside a JSON file."

### When Is Binary a Poor Choice?

If the primary need is **operators opening and editing configs in a text editor**, saving a few hundred bytes via binary rarely justifies losing debuggability and adding migration friction. Choose by **workload and operational workflow**, not microbenchmark speed alone.

## 33. Case Study 1: Exporting a CSV Report with Vietnamese Names

A sales system needs to export an order list for accounting:

```text
Order ID | Customer Name | Total (minor units)
OD-01    | Hà            | 32000
OD-02    | Minh, An      | 45000
```

### Contract Requirements

- UTF-8 encoding; does the consumer expect or handle a BOM?
- Delimiter: comma, semicolon, or tab?
- First row is the header.
- Code `OD-01` is a string and must not be coerced.
- Money is an integer in minor units—never floats.
- User-supplied data must not turn into unintended spreadsheet formulas.
- Fields containing commas and newlines must be properly quoted.

### Export Code

```python
import csv
from pathlib import Path


def export_orders(path: Path, rows: list[dict[str, object]]) -> None:
    fieldnames = ["order_id", "customer_name", "amount_minor"]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            amount = row["amount_minor"]
            if type(amount) is not int or amount < 0:
                raise ValueError("amount_minor must be a non-negative integer")
            writer.writerow({
                "order_id": str(row["order_id"]),
                "customer_name": str(row["customer_name"]),
                "amount_minor": amount,
            })
```

This snippet illustrates encoding, quoting, and integer amount checks. It **does not yet defend against CSV formula injection on user-controlled fields**, nor guarantee atomic or crash-durable file writes.

### Handling Formula Injection at the Right Layer

Never assume `csv.writer` prevents spreadsheets from executing formulas. Identify the **target spreadsheet software**, import rules, text-cell protections, and characters/prefixes interpreted as formulas. In some cases, exporting **XLSX with explicit text cell types** gives cleaner control; also test downstream tools rather than trusting a single escape character across every dialect.

### Handling Rollback When an Export Fails Mid-Way

If exporting 1 million rows hits a validation error at row 500,000, the file may already be half-written. To avoid publishing a corrupt file, **write to a temporary file → validate → atomic replace** per OS constraints. In larger systems, export jobs typically produce separate artifacts transitioning from `PENDING` to `READY` instead of overwriting a shared filename directly.

## 34. Case Study 2: Updating a JSON Config Without Losing the Old Version

A service has a file:

```json
{
  "schema_version": 1,
  "listen_port": 8080,
  "retry_limit": 3
}
```

An administrator wants to change `retry_limit` from 3 to 5. Requirements:

1. Preserve the old config if the new input is invalid.
2. Readers never observe half-written JSON.
3. The service never receives an invalid port or negative retry limit.
4. Concurrent updates do not silently lose changes.
5. Versions can be audited and restored after failure.

### Conceptual Flow

```mermaid
flowchart TD
    A["Read current config + version"] --> B["Build candidate config"]
    B --> C{"Validate schema and business rules"}
    C -- "Invalid" --> D["Reject; keep current config untouched"]
    C -- "Valid" --> E["Check permissions/version with sync mechanism"]
    E --> F["Write temp file on same filesystem"]
    F --> G["Flush/fsync per durability requirement"]
    G --> H["Atomic replace and directory sync where appropriate"]
    H --> I["Controlled notification/reload"]
```

### Simple Validation Example

```python
def validate_config(value):
    if not isinstance(value, dict):
        raise ValueError("Config must be an object")
    if value.get("schema_version") != 1:
        raise ValueError("Unsupported version")
    port = value.get("listen_port")
    retry = value.get("retry_limit")
    if type(port) is not int or not (1 <= port <= 65535):
        raise ValueError("Port out of valid range")
    if type(retry) is not int or not (0 <= retry <= 20):
        raise ValueError("retry_limit out of valid range")
    return value
```

In Python, `bool` subclasses `int`. Using `type(port) is int` here avoids accidentally accepting `True` as port 1. A real schema validator should also check **extra fields, missing types, permissions, and cross-field dependencies**.

### The Hard Part: Concurrent Writers

Two admins read version 1, each edits a different field, and both replace the file. Without locking or write-time version checks, **the second write overwrites the first admin's change** even though both replaces were atomic.

Guaranteeing merged updates requires **coordination protocols or single-owner resource access**. If multiple components modify config continuously, a database or config store supporting transactions and watches/versioning may fit better.

## 35. Case Study 3: From Binary Sensor Records to Data Analytics

An IoT platform has thousands of sensors periodically reporting temperatures. We want compact raw storage, decodable across versions, and time-series historical analytics.

### System Requirements

- Explicit per-record payload size.
- No confusion between `milli °C` and `°C`.
- Sensor identity and measurement time recorded.
- No data loss when readings arrive late or duplicated.
- Store millions of records and query a few columns efficiently.
- Detect truncated or malformed records.

### Designing the On-Wire Record

Example binary message fields:

```text
Magic/version | sensor_id | timestamp_ms | temp_milli_c | quality
```

The contract must specify:

1. Exact width and signedness of each field.
2. **Byte order**.
3. Timezone and **epoch** of `timestamp_ms`, e.g., milliseconds since Unix epoch UTC.
4. Valid temperature range and meaning of `quality`.
5. Ordering, duplicate handling, and message version rules.

### Never Rely on Packet Arrival Order to Infer Measurement Time

Networks delay or reorder packets. If the server uses "arrival time" as the sensor's measurement time, offline buffering followed by catch-up bursts will distort timelines.

Each record can carry:

- `measured_at` — **device measurement timestamp** under the chosen clock source.
- `received_at` — **server receipt timestamp**.
- `sequence` — per-device sequence number used to spot gaps/duplicates per protocol.

These fields carry distinct meanings; sensor clocks can drift, requiring calibration policies and quality flags.

### Moving into the Analytics Store

Conceptual pipeline:

```mermaid
flowchart LR
    S["Sensor bytes"] --> G["Gateway: check header/version"]
    G --> V["Decode + validate + deduplicate"]
    V --> L["Durable log/message store"]
    L --> P["Batch/stream transform"]
    P --> C["Parquet/columnar partitions"]
    C --> Q["Query: time range, sensor_id, aggregation"]
```

Ingestion can use binary records to minimize wire overhead, while analytics uses Parquet for column pruning and compression. **Both stages need not share one format**; format conversion must preserve schema contracts and integrity.

### Delivery Semantics and Deduplication

If a gateway retries after missing an ACK, the server may see the same record twice. A logical key like `(sensor_id, sequence)` aids deduplication over a bounded identifier lifetime. Never assume `sequence` grows endlessly without wrapping or resetting on reboot; the protocol must define this.

### When to Use CSV Instead of Binary?

With a handful of sensors and technicians opening data directly in spreadsheets, CSV may be simpler. With millions of records per second and tight bandwidth/CPU budgets, benchmark compact formats and streaming pipelines. **Actual workload**, not the label "binary," decides.

## 36. Common Misconceptions

### "Text files do not contain binary"

False. On a filesystem, **every regular file is bytes**. "Text" means bytes are interpreted as characters under a chosen encoding and format.

### "Renaming `.bin` to `.txt` turns a file into text"

No. Extensions do not alter bytes. You must **convert/encode** into the desired format.

### "Programs can always deduce encoding from raw bytes alone"

No universal guarantee exists. Some encodings carry BOMs or signatures; UTF-8 catches invalid byte sequences, yet many byte arrays are valid in multiple codepages. Rely on **trusted contracts/metadata**.

### "`len(text)` always equals bytes on disk"

No. One Unicode code point can take multiple UTF-8 bytes; one visual grapheme can comprise multiple code points.

### "Since UTF-8 reads ASCII, all legacy text files are UTF-8"

No. Many legacy encodings contain bytes invalid in UTF-8 or silently decode into wrong characters without raising errors.

### "Using `errors='ignore'` fixes corrupt files"

No. It drops data silently, breaking IDs, validation strings, and critical text.

### "UTF-8 always requires a BOM"

No. UTF-8 does not need a BOM for byte ordering. Some tools emit BOMs by convention; parsers need an explicit policy.

### "Newlines are always `\n`"

No. CRLF and CR also occur. Text mode may normalize newlines, whereas binary mode preserves raw bytes.

### "Every physical line in CSV is one record"

Not always. Quoted CSV fields can embed newlines, spanning one logical record across multiple physical lines.

### "`split(',')` is enough to parse CSV"

No. Commas can appear inside quoted fields alongside escapes, dialects, and embedded newlines.

### "CSV preserves numeric, date, and null types accurately by default"

No. CSV cells are text governed by dialect; importers must apply schemas. Codes like `00123` may need preservation as strings.

### "A CSV writer prevents malicious formulas automatically"

No. The writer handles CSV syntax; it does not prevent spreadsheets from evaluating leading formula prefixes.

### "JSON can represent every language object natively"

No. JSON has a small type set and lacks native datetimes, bytes, tuples, or functions; explicit mappings are required.

### "If JSON parses without error, the data is valid"

No. Schemas, business constraints, permissions, and consistency still apply.

### "Large JSON numbers are always safe between Python and JavaScript"

No. JavaScript `Number` loses exact integer precision outside the safe integer range.

### "Standard JSON allows comments and NaN"

No. Standard JSON permits neither comments nor `NaN`/`Infinity`. Extensions exist, requiring explicit dialect agreement.

### "Duplicate keys in JSON always cause an error"

No. Parsers may keep the last key or behave differently. Reject duplicate keys or eliminate ambiguity on sensitive inputs.

### "An object's keys always serialize to identical bytes regardless of order"

No. Whitespace, escaping, key ordering, and number formatting can differ. Hashing/signing JSON requires canonicalization or exact byte agreements.

### "Binary integers carry their own signedness and endianness"

No. `FF FE` is just two bytes; schemas/byte order must specify how to decode it.

### "Dumping raw C structs to disk is portable"

No. Padding, alignment, ABI, compilers, and endianness make native memory layouts non-portable across platforms.

### "Magic bytes prove a file has not been tampered with"

No. Magic bytes aid format recognition; they offer no cryptographic authenticity.

### "Binary is always faster and smaller than text"

Not across all workloads. Gzipped JSON can be smaller than uncompressed binary; parser speed depends on libraries, data, and hardware.

### "Parquet is a transactional database"

No. Parquet is a columnar file format; multi-writer transactions and versioning require an additional metadata/transaction layer.

### "Renaming a schema field without changing its type has no impact"

No. Older readers may miss the field, or semantics/units may have changed.

### "Serializing an object to a file restores everything"

No. Connections, locks, OS descriptors, threads, aliasing, and external resources have process-bound lifecycles.

### "`pickle` is safe because the file sits on disk"

No. File sources can be tampered with, and unpickling untrusted input can execute dangerous behavior.

### "Small compressed files cannot consume much RAM when decompressed"

No. Compression ratios can be huge; enforce caps on **decompressed size**.

### "`write`, `flush`, and `fsync` are the same"

No. They target different layers/guarantees. Even then, `fsync` on one file does not make multiple files a transaction.

### "`os.replace` automatically prevents lost updates across writers"

No. Atomic replace avoids publishing half-written target files under suitable conditions, yet two writers can still read the same stale version and overwrite one another.

### "A valid checksum means business correctness"

No. Byte-valid data can contain negative prices, wrong tenants, or lost updates.

### "Having a file on disk means having a backup"

No. Backups require recoverable copies with retention, integrity checks, isolated permissions, and restore testing.

### "If the path is right, opening the file always succeeds"

No. Permissions, working directory, symlinks, mounts, and OS policies affect outcomes.

### "Closing a file guarantees zero data loss on power failure"

No universal guarantee exists. You must account for caches, syncing, filesystems/devices, and write protocols.

### "One JSON file can replace a database for every workload"

No. Under multiple writers, queries, transactions, and isolation requirements, a database is usually the right choice.

## 37. Practice Exercises

For calculation problems, state **units, encodings, versions, and assumptions**. For design problems, identify which guarantees are genuinely needed: readability, byte exactness, consistency, durability, security, or concurrency support. Attempt these before reading the answers.

**Exercise 1 — Bytes and characters.** A file holds UTF-8 bytes for `"Aộ"`. Are Python `str` length and UTF-8 byte length guaranteed equal? Explain.

**Exercise 2 — Hex.** What is the hexadecimal representation of `b"ABC\n"`? Which byte represents the newline in UTF-8?

**Exercise 3 — Text vs. binary.** Why call PNG binary and JSON text when both are stored as bytes? Does renaming `.png` to `.txt` make a PNG into text?

**Exercise 4 — Encoding.** A file beginning with byte `FF` fails strict UTF-8 decoding. Can you conclude the file is corrupt? Give two other possibilities.

**Exercise 5 — UTF-8 BOM.** What might leading bytes `EF BB BF` indicate in a file expected to be UTF-8? In Python, which encoding strips a leading BOM during decoding?

**Exercise 6 — Newlines.** Distinguish LF and CRLF in hexadecimal. Why might reading in text mode not preserve original newline bytes?

**Exercise 7 — Working directory.** A program reads `data/config.json` from an IDE yet fails under a service manager. What is one path hypothesis?

**Exercise 8 — File modes.** Why can `open("important.txt", "w")` lose data before `write` is called? Which mode reads raw bytes?

**Exercise 9 — Streaming.** Compare peak RAM of `Path.read_bytes()` versus reading a 10 GB file in 64 KiB chunks. Can you claim streaming uses strictly 64 KiB total RAM?

**Exercise 10 — Byte order.** Bytes `01 00` are read as uint16 little-endian and big-endian. What are both results?

**Exercise 11 — Signedness.** Bytes `FF FE` are read as signed 16-bit big-endian and unsigned 16-bit big-endian. What are the results?

**Exercise 12 — Struct layout.** A record packs uint16, int32, and uint8 in order with no padding. How many bytes long is it? Why avoid dumping raw native C structs?

**Exercise 13 — Binary header.** A 10-byte header plus 7 bytes per record. What is the ideal total size in bytes of a valid file holding 250 records?

**Exercise 14 — Truncated binary.** A header declares 20 records, yet the file contains only 10 + 19×7 bytes. What should the parser do instead of reading out of bounds?

**Exercise 15 — Serialization.** An object holds a file handle and a data list. To send it over a network, which part should be serialized, and why not transmit the raw descriptor?

**Exercise 16 — JSON types.** Does standard JSON support `NaN`, comments, or native timestamp types? If not, what should you do?

**Exercise 17 — Large JSON numbers.** Why is JSON number `9007199254740993` risky when consumers use JavaScript `Number`? Suggest a safer ID representation.

**Exercise 18 — `null` vs. missing fields.** How might `{"nickname":null}` and `{}` differ in a PATCH API?

**Exercise 19 — Duplicate keys.** Given `{"role":"user","role":"admin"}`, should you assume every parser behaves identically? State a safe policy.

**Exercise 20 — CSV quoting.** Customer name `"Minh, An"` and multiline notes are exported to CSV. Why are `split(",")` and counting physical lines unsuitable parsers?

**Exercise 21 — CSV types.** Item code `00123` becomes `123` when opened in a spreadsheet. What error occurred, and how do you prevent it?

**Exercise 22 — CSV formulas.** User-entered input starts with `=1+1`. Why check this when exporting CSV for spreadsheets even though `csv.writer` emits valid syntax?

**Exercise 23 — XML.** An XML parser reads `<quantity>zero</quantity>` cleanly. Does that guarantee business validity? Name a specific risk if a parser resolves untrusted external entities unchecked.

**Exercise 24 — YAML.** Why avoid YAML loaders capable of instantiating arbitrary objects on untrusted input? Does `safe_load` automatically guarantee business validity?

**Exercise 25 — NDJSON.** A file has three valid JSON lines and a truncated final line from a crash. What policy should a reader adopt?

**Exercise 26 — Binary interchange.** Give one reason to choose Protobuf, one to choose CBOR, and one case where JSON remains preferable. Is any single format always smallest/fastest?

**Exercise 27 — Parquet.** A warehouse stores 100 million records with 40 columns while queries read only 2 columns. Why can columnar formats help? Does Parquet automatically provide multi-writer transactions?

**Exercise 28 — Schemas.** `{"temperature":23.5}` is parsed by two systems assuming °C and °F respectively. Does parsing fail? What is missing from the contract?

**Exercise 29 — Schema evolution.** A new writer adds `quality`, while old readers reject unknown fields. Is this change forward-compatible for those readers? How should you upgrade?

**Exercise 30 — Pickle.** Why is `pickle.load` on files downloaded from the Internet not harmless data parsing? Name alternative formats/designs when only DTOs are needed.

**Exercise 31 — Compression bombs.** A 2 MB compressed archive expands to 10 GB. Does a 5 MB input cap suffice to protect RAM?

**Exercise 32 — Hashes.** You download both a file and its SHA-256 checksum from an untrusted website. Does a matching hash prove authenticity from the official publisher? Why?

**Exercise 33 — `flush`/`fsync`.** An application calls `file.flush()` right before power loss. Can durability be promised? What other cache layers and operations matter?

**Exercise 34 — Atomic replace.** Why is writing a temporary file then calling `os.replace` usually safer than truncating the target directly? Does it solve all power-loss and multi-writer issues automatically?

**Exercise 35 — Lost updates.** Two processes both read `counter=10`, increment it, and write via atomic replace. What can the final result be? Name synchronization solutions.

**Exercise 36 — Backups.** A JSON config was written durably yet contains bad settings preventing startup. Why does `fsync` fail to recover it? What else is required?

**Exercise 37 — Format selection.** Suggest formats to evaluate for: operator-edited configs; accounting tables; scanning a few columns across huge event tables.

**Exercise 38 — ID representation.** User code `000017`. Why not store it as an integer if exact preservation matters? What schema rules should be documented?

**Exercise 39 — CSV case study.** An export hits a validation error at row 500,000. How do you avoid publishing a half-written `export.csv`?

**Exercise 40 — Config case study.** Two admins edit different fields from the same config version using atomic replace without locks/version checks. How can the outcome go wrong?

**Exercise 41 — Sensor case study.** Messages carry `sensor_id`, `sequence`, `measured_at`, and `received_at`. Why distinguish both timestamps and sequence?

**Exercise 42 — End-to-end correctness.** A file transmitted over HTTPS arrives intact, matches its checksum, and lands on disk. Why must the app still check schemas, permissions, and business logic?

## 38. Answers and Explanations

### Exercise 1 — Bytes Differ from Characters

Not necessarily equal. `"Aộ"` has `2` Unicode code points per Python `len`; `A` takes 1 UTF-8 byte and `ộ` takes 3 UTF-8 bytes here, totaling **4 bytes**. Visible character counts can also differ from code-point counts for complex graphemes.

### Exercise 2 — Hexadecimal

`b"ABC\n"` in hex is `41 42 43 0A`, or string `4142430a`. LF newline is byte `0A`. Files using CRLF contain `0D 0A` instead of a single LF.

### Exercise 3 — Text vs. Binary

JSON consists of bytes **decoded into Unicode text** and structurally parsed; PNG uses a binary layout with format-specific chunks/metadata/image payloads. Changing extensions **never modifies bytes**, so it does not convert formats.

### Exercise 4 — UTF-8 Decode Failure

You cannot conclude the file is corrupted. It may be:

- A **binary file** not meant as UTF-8.
- A text file in **another encoding**, such as a legacy codepage.
- Actually truncated/corrupted UTF-8.

Determine the source, check encoding contracts, or preserve raw bytes for analysis before altering anything.

### Exercise 5 — BOM

Leading `EF BB BF` may be a **UTF-8 BOM**. In Python, `decode("utf-8-sig")` or opening with `encoding="utf-8-sig"` strips a leading BOM cleanly per rules. Do not strip leading bytes unless the file is known to be BOM-prefixed UTF-8 text.

### Exercise 6 — LF/CRLF

LF is byte `0A`; CRLF is `0D 0A` in ASCII/UTF-8. Text mode can normalize or translate newlines; open `"rb"` to inspect exact bytes.

### Exercise 7 — Relative Paths

`data/config.json` resolves against the process's **current working directory**. An IDE and a service manager may launch from different directories, missing or finding different files. Configure explicit paths or resolve relative paths against a defined application root.

### Exercise 8 — Mode `w`

`w` creates or truncates the target immediately on open, wiping contents even before `write`. To read existing bytes use `rb`. To avoid overwriting an existing name, use `x` where appropriate.

### Exercise 9 — Streaming

`read_bytes()` allocates byte storage proportional to file size (**`O(N)`**). Chunk streaming uses chunk buffers proportional to `B` (64 KiB here); still, never claim **strictly 64 KiB total RAM**, because Python objects, runtime buffers, OS page cache, parsers, and temporaries also consume memory.

### Exercise 10 — Endianness

For `01 00`:

- **Little-endian uint16:** `0x0001 = 1`.
- **Big-endian uint16:** `0x0100 = 256`.

Same bytes yield different values; formats must mandate byte order.

### Exercise 11 — Signedness

For `FF FE` in big-endian:

- **signed two's complement int16:** `-2`.
- **unsigned uint16:** `65534`.

Parsers must know exact signedness and width.

### Exercise 12 — Record Size

`uint16` 2 bytes + `int32` 4 bytes + `uint8` 1 byte = **7 bytes** without padding. Native C structs may insert ABI/compiler-dependent padding and alignment and should not serve as a default wire format.

### Exercise 13 — Binary File with Header

\[
S=10+250\times7=10+1750=\boxed{1760\ \mathrm{bytes}}.
\]

This assumes the illustrated layout with no trailing metadata.

### Exercise 14 — Truncated File

The header expects `10+20×7=150` bytes while the file holds only `10+19×7=143` bytes. The parser must **reject/flag truncated input** or follow defined recovery rules without reading past buffer bounds or treating the missing record as present.

### Exercise 15 — DTO Serialization

Serialize **business data** needing transfer, such as the list and allowed fields. A file handle is an OS resource bound to **process identity, permissions, and lifetime**, so raw descriptor integers carry no general meaning across processes/machines; transmit content or use dedicated handle-passing OS mechanisms if truly needed.

### Exercise 16 — Types Missing in JSON

Standard JSON **lacks native NaN, comments, or timestamps**. Therefore:

- Reject or convert NaN explicitly per policy.
- Use valid JSON or explicitly agree on a commented dialect.
- Represent timestamps via strings/numbers with defined timezone, units, and schemas.

### Exercise 17 — Large Integers

JavaScript `Number` loses precision on integers beyond safe integer bounds (`2^53 - 1` magnitude). Use **JSON strings for large IDs** with an explicit schema, or use cross-language exact numeric encodings.

### Exercise 18 — Null vs. Missing

Depending on the PATCH contract, `null` may mean **clear/reset nickname**, while an omitted field means **leave unchanged**. Other APIs define it differently. Document explicitly because conflating both can erase data unintentionally.

### Exercise 19 — Duplicate Keys

No. Parsers may keep the first or last value or behave differently. On sensitive inputs, **reject duplicate keys**, enforce clear schemas, and ensure proxies/validators/applications agree consistently.

### Exercise 20 — CSV Quoting

The field `"Minh, An"` contains a comma belonging to **field data**, not a column boundary. Multiline notes can span multiple physical lines while remaining **one CSV record**. Use a dialect-aware parser supporting quoting and escaping.

### Exercise 21 — Preserving Item Codes

This is **type inference on import**, stripping leading zeros. Item codes should be stored/imported as **strings**, declared in schemas, and configured in importers to avoid numeric conversion.

### Exercise 22 — CSV Formula Injection

Spreadsheets may interpret cells starting with `=` as formulas despite valid CSV syntax. Enforce **untrusted-data handling rules for target spreadsheets**, text import configurations, or formats like XLSX with explicit text cell types rather than expecting `csv.writer` to prevent it.

### Exercise 23 — XML

An XML parser accepts `<quantity>zero</quantity>` as well-formed syntax even though it **violates a positive-integer schema**. With untrusted XML, improper external entity/DTD/resource resolution risks **XXE, unauthorized data access, or resource exhaustion**.

### Exercise 24 — YAML Loaders

Unsafe loaders support **instantiating arbitrary objects or behaviors beyond plain data** via tags/constructs in input. Safe loaders block one risk class yet **do not replace schema validation, size limits, and business authorization**.

### Exercise 25 — NDJSON and Final Record

Choose a clear policy: **reject the entire file** and trigger recovery, or **discard only a truncated trailing line** inside a verified offset/commit recovery procedure. Never silently drop arbitrary malformed lines that could represent critical transactions.

### Exercise 26 — Format Selection

- **Protobuf:** useful when polyglot RPCs need schemas, field numbers, and message evolution.
- **CBOR:** fits compact binary structured data with extensibility in protocols like IoT.
- **JSON:** readable with universal tooling when payloads are moderate or developers need easy debugging.

No format guarantees smallest size and highest speed across every dataset and library.

### Exercise 27 — Columnar

Columnar formats can **read only the 2 needed columns**, using column-level compression/encoding and metadata instead of parsing all 40 columns on every record. Parquet **is not a transactional database**; concurrent writes/commits require a metadata/transaction layer or file coordination process.

### Exercise 28 — Units of Measurement

JSON parses fine, yet both systems **disagree semantically** and miscompute. Schemas must declare **explicit units** (e.g., `temperature_c`) or a `unit` field, valid ranges, and conversion rules.

### Exercise 29 — Version Compatibility

**Not** compatible with the described old reader: it rejects unknown fields. Upgrade old readers to accept/ignore optional fields, deploy consumers before producers, or version endpoints/schemas and migrate per policy.

### Exercise 30 — Pickle

`pickle.load` on untrusted input can execute dangerous behavior when reconstructing Python objects. For DTOs, prefer **JSON/CBOR/Protobuf** or data formats with safe parsers and schemas combined with validation/bounds.

### Exercise 31 — Decompression Bombs

**Insufficient.** A 2 MB input passes the 5 MB limit yet expands to 10 GB. Enforce caps on **decompressed bytes**, entry counts, nesting, CPU/time, disk usage, and memory.

### Exercise 32 — Hashes and Trusted Sources

No. If an attacker controls both file and checksum, they supply **the hash of the tampered file**. Matching hashes confirm consistency against a **trusted digest**, whereas verifying publishers requires digital signatures, authenticated metadata/channels, or proper trust chains.

### Exercise 33 — Flush and Sync

`file.flush()` normally only flushes the user-space stream buffer to the OS; it does not ensure power-loss durability. Understand `os.fsync(fd)` or equivalents, metadata/directory policies, filesystems, and hardware devices. Each OS/storage stack has distinct limits and guarantees.

### Exercise 34 — Atomic Replace

Writing a temp file avoids **truncating the target before new contents are complete**; atomic replace when supported helps readers see old or new versions cleanly. You still need **file/directory syncing** for durability and **locks/version checks** for concurrent writers.

### Exercise 35 — Lost Updates

The result can be **11** instead of 12. Each writer computes from `counter=10` and the second overwrites the first. Use locks spanning read–modify–write, atomic compare-and-swap/version checks, or suitable database transactions.

### Exercise 36 — Backups Differ from `fsync`

`fsync` can durably persist **bad contents**, offering no rewind in time. Retain the previous valid config, validate/health-check before publishing, and maintain **backups/version history + tested rollback procedures**.

### Exercise 37 — Format Choices

- Hand-edited configs: **TOML, YAML, JSON**, or plain text with explicit schemas; weigh comments, typing, and tooling.
- Accounting tables: **CSV** with explicit dialect/encoding/types and formula-injection guards, or **XLSX** for controlled cell types.
- Scanning few columns on massive datasets: **Parquet/columnar** or an appropriate columnar analytics store.

### Exercise 38 — IDs with Leading Zeros

`000017` is an **identifier**, not an arithmetic quantity. Storing integer `17` breaks formatting and matching. Use strings with schema rules stating **length, allowed characters, and preservation of leading zeros**.

### Exercise 39 — Failed Export Mid-Way

Do not publish `export.csv` directly while writing. Write to a **restricted temporary file**, validate every record, flush/sync if needed, then perform **atomic replace/rename** per filesystem semantics and transition job state to `READY`. On error, remove or log the temp file while keeping the prior published output intact.

### Exercise 40 — Two Config Writers

Each admin reads an old snapshot, edits one field, and replaces; the later replace can **erase the other admin's valid change** even with zero partial writes. Add locks or atomic version checks, schema-aware merging, or a transactional config store.

### Exercise 41 — Sensor Timestamps and Sequence

`measured_at` records **device measurement time** and `received_at` records **server arrival time**; networks delay or drop connections. `sequence` helps spot missing/duplicate/out-of-order messages within defined scopes, while wrap/reset and device authentication still need handling.

### Exercise 42 — End-to-End Correctness

HTTPS protects transport per protocol, checksums verify bytes, and the filesystem persists bytes. Yet valid JSON bytes can still contain `quantity=-10`, unauthorized requests, or cross-tenant data. Enforce **proper parsing, schema validation, authorization, consistency, and business rules** before letting data take effect.

**Section takeaway:** Saving/transmitting **exact bytes** is only part of correctness. Data is truly trustworthy only when readers know its **encoding, schema, version, origin, permissions, timestamps, and durability level**.

## 39. Practical Checklist Before Storing or Exchanging Data

A reliable file format should be designed as an **interface across runs, processes, platforms, and software versions**, not merely a quick way to "dump bytes."

### A. Data Representation

1. **What is the exchange unit?** Full document, per record, per message, or byte stream?
2. **Is the data text or a binary layout?** Define explicitly rather than relying on extensions.
3. **If text, which encoding?** UTF-8, BOM, newlines, normalization, and invalid-byte handling?
4. **If binary, what byte order and field lengths?** Are signedness, alignment, and padding specified?
5. **Are there magic bytes or format identifiers?** Use for identification, never confuse with cryptographic authentication.
6. **Are there length/count fields?** Do parsers check overflow, truncation, and bounds before allocating?
7. **Are string IDs separated from arithmetic numbers?** Could IDs carry leading zeros or exceed safe integers?
8. **Do datetimes specify timezone, units, and epoch?** A bare numeric timestamp fails if peers use different units.
9. **Do money/measurements specify exact unit rules?** Never let producers and consumers guess.

### B. Format and Schema

10. **Why choose this format?** Readability, storage efficiency, streaming, schema evolution, or compatibility?
11. **Is there a formal schema?** Field names, types, required/optional, nullability, bounds, and semantics?
12. **How are unknown fields/duplicate keys handled?** Do producers and consumers share one policy?
13. **Are versioning and migration defined?** Are old readers and new writers compatible where required?
14. **Are business rules validated?** Syntax parsing alone is insufficient.
15. **Are escaping/quoting handled?** Commas, quotes, and newlines behave differently in CSV/XML/JSON.
16. **Are cross-language tests run?** Do Python, JavaScript, and Java/C++ agree on large numbers and types?
17. **Do signed/hashed payloads define canonicalization?** Never assume serializers emit identical bytes.

### C. Efficient Reading and Writing

18. **How large can files grow?** Avoid loading everything into RAM unnecessarily.
19. **Is chunked or line-by-line streaming suitable?** Bound long lines, large records, and buffers.
20. **Is sequential or random access needed?** Fixed-size records, offset indexes, or row/column formats?
21. **Is compression used?** Measure size, compression/decompression CPU, and decompression caps.
22. **Are time and RAM measured?** Include wall-clock time, CPU time, bytes, records/sec, and peak RAM.

### D. Durability and Concurrency

23. **Does the open mode destroy old files?** `w`/`wb` truncates; `a` does not create transactions.
24. **If the process dies mid-write, how can the file break?** Header mismatch, truncated records, unclosed JSON.
25. **Are temp writes and atomic replace used?** Confirm same-filesystem and target permission rules.
26. **Are flushing and syncing applied appropriately?** Distinguish stream buffers, OS caches, file syncs, and directory syncs.
27. **Are there multiple writers?** Are locks, version checks, or database transactions needed?
28. **Can published data be rolled back?** Are prior versions and tested backup/restore flows available?
29. **Are durability and validity kept distinct?** Durably persisting wrong data is still a failure.

### E. Security and Verification

30. **Is the data source trusted?** Never unpickle or unsafe-load YAML from untrusted inputs.
31. **Are size/depth/record limits enforced?** Both before and after decompression?
32. **Are path traversal, symlinks, or file-permission risks handled?** Especially during extraction and client-named writes.
33. **Can sensitive fields leak during serialization?** Never dump internal objects carrying secrets directly.
34. **Is CSV formula injection possible?** Will spreadsheets evaluate cells as text or formulas?
35. **Are hashes/signatures used when origin authentication is needed?** Plain checksums do not prove trust.
36. **Do files and backups enforce least-privilege permissions?** Never widen permissions broadly just to silence `PermissionError`.
37. **Are authentication and authorization enforced at the app layer?** Byte-valid files can still belong to another tenant.

### F. Minimum Recommended Tests

38. **Round-trip:** encode → decode preserves values and contract semantics.
39. **Encoding:** Vietnamese characters, emojis, invalid bytes, and BOMs handled properly.
40. **Boundaries:** empty files, missing records, huge counts, bad headers, duplicate JSON keys.
41. **Compatibility:** readers and writers across versions and languages.
42. **Crash/restart:** recovery from temp files or incomplete trailing records per policy.
43. **Concurrency:** concurrent writers do not silently drop updates.
44. **Security:** huge payloads, deep nesting, path traversal, CSV formulas, unsafe parsers.
45. **Recovery:** actually restore a real backup and validate restored records.

### Quick Decision Table

| If the primary question is… | Approach |
| --- | --- |
| Users must read/edit in a text editor? | UTF-8 text, readable format, schema, atomic write |
| Passing nested objects over APIs? | JSON or format with schema, validation, versioning |
| Exporting tables for end users? | Dialect-explicit CSV or XLSX with proper cell types |
| Appending millions of event records? | NDJSON/binary records/log store with defined crash recovery |
| Bandwidth-constrained devices? | Explicit binary schema; measure size/CPU/durability |
| Scanning few columns across massive data? | Parquet/columnar with suitable partitions and metadata |
| Concurrent edits to shared state? | Transactional/versioned DB or config store instead of unmanaged single files |
| Proving an adversary did not alter a file? | Signatures/MACs under a trust model, not plain CRC |
| Surviving power loss? | Explicit durability design + fsync/transactions/backups per platform |

## 40. Vocabulary and Overall Synthesis

### Key Terms

| Term | Meaning |
| --- | --- |
| **Persistent data** | Data required to survive process lifetimes under storage guarantees |
| **File** | Object storing byte sequences and metadata via a filesystem |
| **Text file** | Bytes interpreted as text using a chosen encoding/format |
| **Binary file** | Bytes with specialized layouts or not directly interpreted as plain text |
| **Unicode** | Standard defining code points and text rules |
| **Encoding** | Mapping from character strings to bytes |
| **UTF-8/BOM** | Common Unicode encoding and optional leading byte-order marker |
| **Endianness** | Byte ordering of multi-byte numeric values |
| **Signedness** | Convention for representing negative numbers vs. non-negative only |
| **Serialization** | Converting logical data into storable/transmittable representations |
| **Deserialization** | Reading representations back into data under a contract |
| **Payload/header** | Content and control metadata of a format |
| **Magic bytes** | Leading bytes providing preliminary file-type/version hints |
| **Schema** | Rules for fields, types, value domains, and data meaning |
| **Schema evolution** | Modifying schemas across versions alongside compatibility rules |
| **JSON/CSV/XML** | Text interchange format families with distinct strengths |
| **NDJSON** | Multiple JSON values delimited by newlines per convention |
| **Protobuf/Avro/CBOR** | Examples of diverse binary/schema-based options |
| **Parquet** | Column-oriented file format for analytical datasets |
| **Stream/buffer** | Incremental byte processing and temporary buffering to reduce I/O cost |
| **Compression** | Re-encoding data to reduce storage size where effective |
| **Checksum/hash** | Value aiding detection of byte differences/integrity issues |
| **Authenticated encryption** | Mechanism cryptographically protecting confidentiality and integrity |
| **Atomic replace** | Replacing files without exposing half-written state under suitable conditions |
| **Durability** | Guarantee that data survives specified failures under a system contract |
| **Lost update** | Concurrent writers overwriting one another's changes |
| **TOCTOU** | Situation where conditions change between time of check and time of use |
| **Backup/restore** | Saving and restoring data versions under policy |

### Connecting Concepts into One Data Pipeline

```mermaid
flowchart TB
    A["Objects/data in application"] --> B["Schema + validation"]
    B --> C{"Appropriate format?"}
    C --> D["Text: JSON, CSV, XML, NDJSON"]
    C --> E["Binary: schema records, CBOR, Protobuf, Parquet"]
    D --> F["Encode to bytes"]
    E --> F
    F --> G["Buffers + OS file API / network"]
    G --> H["File/storage/remote service"]
    H --> I["Read bytes + decode/deserialize"]
    I --> J["Validate version, structure, business rules, permissions"]
    J --> K["Data safely used/recovered"]
```

Each step carries distinct failure modes and guarantees:

- **Valid encoding** does not prove schema validity.
- **Valid schema** does not prove caller authorization.
- **Atomic replace** does not prove power-loss durability or freedom from lost updates.
- **Valid hashes** do not authenticate sources if the digest comes from an untrusted source.
- **Existing backups** do not prove restores will succeed.

### Conclusion

Text files, binary files, and data interchange formats all begin as **sequences of bits/bytes**; the crucial distinction lies in **interpretation rules and operational goals**. Text requires encodings and text rules; binary requires field layouts, byte order, and versioning. JSON, CSV, XML, NDJSON, or formats like Protobuf and Parquet are **design choices**, not a ladder where "newer is always better."

For data to survive and stay intelligible across runs, languages, and machines, define **schemas, compatibility, validation, and security**. To keep data from being lost or corrupted when failures hit, combine **controlled buffering, durable writes, consistent updates, concurrency control, and backups**. Separating these responsibilities clearly lets engineers build storage and data-exchange systems that are **byte-accurate, semantically sound, and practically recoverable**.
