# Lossless Compression, Lossy Compression, and Limits of Compressibility

A 100 MB document can sometimes be compressed down to a few MB, whereas a 100 MB JPEG image barely shrinks when placed inside a ZIP archive. A music track can be encoded much smaller if some signal loss is acceptable, while accounting records must never change by even a single digit. These cases raise three fundamental questions: **what does compression rely on, what losses are permissible, and why can't every piece of data be compressed into a smaller file?**

In computer science, **data compression** is the process of representing data in fewer bits according to an encoding and decoding convention. Compression ties directly to **information and representation**: the stored or transmitted bit sequence does not have to match the original representation as long as the decoder can reproduce whatever the contract requires. Depending on that contract, we distinguish **lossless compression** from **lossy compression**.

## Learning Objectives

After this lesson, you can:

1. Describe the compression–decompression process and distinguish **exact recovery** from **approximate reconstruction**.
2. Explain compression ideas using repetition, dictionaries, variable-length codes, and quantization.
3. Read and compute compression ratio and space savings percentage, while assessing overhead and quality impact.
4. Prove via a counting argument why **no lossless compression algorithm can shorten every bit string**.
5. Understand entropy's role in average compression limits and distinguish theoretical results from individual files.
6. Choose suitable compression strategies for files, images, audio, networks, databases, and accuracy-critical workloads.

## 1. Compression and Decompression Model

A compression system consists of an **encoder/compressor** and a **decoder/decompressor**:

```mermaid
flowchart LR
    A["Original data x"] --> B["Encoder / compressor"]
    B --> C["Compressed representation c"]
    C --> D["Decoder / decompressor"]
    D --> E["Reconstructed data x̂"]
    F["Code convention, parameters,\ndictionary if needed"] -.-> B
    F -.-> D
```

Written in functional form:

```text
c = Encode(x)
x̂ = Decode(c)
```

The notation `x̂` (read *x-hat*) denotes the reconstructed data. Depending on the compression method, two conditions apply:

- **Lossless:** `Decode(Encode(x)) = x` for all valid inputs in the codec's supported domain. If the input unit is a byte sequence, every byte must be recovered identically.
- **Lossy:** it is possible that `Decode(Encode(x)) ≠ x`. The decoder only needs to reconstruct a version meeting an **acceptable level of distortion** for the intended use.

Both approaches can produce smaller files; the decisive difference lies in **recoverability**. File extensions, library names, or "quality" sliders are no substitute for knowing what kind of data is preserved.

### Precisely Defining What "Original Data" Means

In some formats, the preserved unit is the **input file's byte sequence**. For lossless images, the unit may be **pixel values decoded into a defined color model**; converting across image formats can alter metadata, container layout, or color profiles even when visual pixel data remains equivalent.

Examples:

- Compressing a text file with gzip and decompressing must return the **exact original byte sequence**.
- Encoding PCM audio samples into FLAC and decoding must return the **original PCM samples** per the encoding specification; if the source was already a lossy MP3, converting it to FLAC cannot restore signal lost during MP3 encoding.
- Converting JPEG to PNG creates an image stored losslessly relative to the pixels decoded at conversion time, yet **does not restore details lost when the JPEG was created**.

Therefore, whenever saying "lossless," always ask: **recovering what exact object, and from which stage of the pipeline?**

## 2. Why Is Data Compressible?

Data often contains **repeated patterns, skewed symbol frequencies, predictable relationships, or fine detail unnecessary for the goal**. Compressors exploit one or more of these traits:

| Trait in Data | Exploitation Idea | Example |
| --- | --- | --- |
| Many identical consecutive bytes/characters | Store value and repeat count | `AAAAAABBB` → `6A3B` in an illustrative code |
| Substrings repeating in multiple places | Reference earlier occurrence or store in dictionary | Repeated phrases in documents/logs |
| Some symbols far more frequent than others | Assign short codes to frequent symbols | Huffman coding |
| Next value predictable from previous values | Store differences or prediction residuals | Numeric sequences, images, audio samples |
| Only approximate reconstruction needed | Drop or coarsen minor variations | Coefficient quantization in images/audio |

**Repetition** and **predictability** create representational redundancy. However, not everything that looks "patterned" to humans is detectable by a given compressor. It requires a fitting algorithm, plus accounting for the cost of storing code tables, metadata, dictionaries, or probability tables.

A compressor does not "create information out of thin air." It chooses a **shorter description** for structured datasets, or deliberately discards distinctions unnecessary in the output.

## 3. Lossless Compression: Preserving Every Byte by Contract

**Lossless compression** fits whenever any alteration would corrupt content or change meaning: source code, documents, transaction records, research data requiring exact comparison, software packages, and inputs to algorithms.

A lossless compressor may employ multiple techniques. Below are three representative ideas.

### 3.1. Run-Length Encoding (RLE)

Consider the byte string:

```text
Original:    AAAAAABBBCC
Byte count:  11
```

Encoding each run as a **(count, byte)** pair gives:

```text
Runs:        (6,A)   (3,B)   (2,C)
Compressed:  06 41  03 42  02 43   [hex]
Byte count:  6
```

Here `41`, `42`, `43` in hex are the ASCII bytes for `A`, `B`, `C`. Each count takes one byte covering 1 to 255. Thus the output takes **6 bytes**, smaller than the **11-byte** input; headers and other format metadata are omitted in this example.

Conversely:

```text
Original:    ABC
Byte count:  3
After RLE:   01 41  01 42  01 43   [hex]
Byte count:  6
```

**RLE lengthens data** when runs are not long enough. This directly illustrates that compression algorithms do not always shrink size.

### 3.2. Implementing Byte-Level RLE in Python

The code below uses `(count, value)` byte pairs. Runs longer than 255 split into multiple pairs; decoder output is capped to illustrate handling untrusted compressed inputs.

```python
def rle_encode(data: bytes) -> bytes:
    if not data:
        return b""

    result = bytearray()
    current = data[0]
    count = 1

    for value in data[1:]:
        if value == current and count < 255:
            count += 1
        else:
            result.extend((count, current))
            current = value
            count = 1

    result.extend((count, current))
    return bytes(result)


def rle_decode(encoded: bytes, max_output: int = 1_000_000) -> bytes:
    if len(encoded) % 2 != 0:
        raise ValueError("RLE sequence must consist of byte pairs")
    if type(max_output) is not int or max_output < 0:
        raise ValueError("max_output must be a non-negative integer")

    result = bytearray()
    for i in range(0, len(encoded), 2):
        count = encoded[i]
        value = encoded[i + 1]
        if count == 0:
            raise ValueError("Run count must be greater than 0")
        if len(result) + count > max_output:
            raise ValueError("Decompressed data exceeds allowed limit")
        result.extend(bytes([value]) * count)

    return bytes(result)


original = b"AAAAAABBBCC"
compressed = rle_encode(original)

print(len(original), len(compressed))   # 11 6
print(compressed.hex())                 # 064103420243
print(rle_decode(compressed) == original)  # True

short = b"ABC"
print(len(short), len(rle_encode(short)))  # 3 6

long_run = b"A" * 300
print(rle_encode(long_run).hex())  # ff412d41 (255 A's, then 45 A's)
```

In this program, `rle_encode` processes `n` bytes sequentially in `O(n)` time. `rle_decode` reads input pairs and writes output bytes, so its time and output memory scale with **decompressed size**, which can far exceed compressed size. This code only illustrates RLE; a real storage format also needs version fields, headers, compatibility rules, and resource limits.

### 3.3. Huffman Coding: Short Codes for Frequent Symbols

In Huffman coding, a lossless code is constructed based on symbol **frequencies or probabilities**. Frequent symbols receive shorter bit strings, while rare symbols receive longer ones. Codewords form a **prefix code**: no symbol's codeword is a prefix of another's, enabling the decoder to split bit streams unambiguously.

An example valid prefix code for four symbols:

| Symbol | Bit code | Length |
| --- | --- | ---: |
| A | `0` | 1 |
| B | `10` | 2 |
| C | `110` | 3 |
| D | `111` | 3 |

With this table, `ABAC` becomes `0 10 0 110`, totaling **7 bits** for four symbols. This only illustrates encoding, **excluding** the overhead of storing or transmitting the code table, end-of-stream markers, and byte alignment. A code table pays off when used long enough for savings to outweigh overhead.

Huffman coding **never relies on deleting symbols**. The decoder must receive full information about the code tree/table and bitstream to restore every symbol accurately.

### 3.4. LZ and Dictionary Compression: Referencing Repeated Strings

The **Lempel–Ziv (LZ)** family exploits repeated **substrings**, not just single symbols. Instead of repeating a multi-character phrase appearing many times, the compressor stores a reference to an earlier position and match length, or uses a dictionary maintained identically by both sides.

For instance, if `"computer science"` repeats many times in a text, later occurrences can be encoded as short back-references whenever the reference costs fewer bits than writing the full phrase again. The decoder reconstructs text from previously decoded output or the synchronized dictionary.

Real formats often **combine techniques**: transforming data to expose patterns, matching repeated strings, and encoding resulting symbols with entropy coding. **DEFLATE** combines LZ77 matching with Huffman coding; it powers gzip streams and many ZIP entries. Note that "ZIP" is an archive container supporting multiple methods, so never assume every ZIP file uses the exact same codec.

### 3.5. Common Applications and Formats

| Data | Common Lossless Choices | What to Understand Properly |
| --- | --- | --- |
| Documents, source code, binaries | ZIP, gzip, zstd | Decompresses to exact input bytes; effectiveness varies with content and settings |
| Images | PNG, lossless WebP or AVIF | Preserves image data per format/conversion rules; metadata may need separate handling |
| PCM audio | FLAC, ALAC | Reconstructs the exact encoded audio samples |
| Columnar data | Dictionary, run-length, delta, and bit packing | Codecs are typically selected per column type and distribution |
| Transport, storage | Stream or block compression | Must balance latency, memory, and random access |

Lossless **does not mean zero cost**: compressors and decompressors consume CPU and RAM, take time, and can occasionally expand inputs.

## 4. Lossy Compression: Accepting Controlled Distortion

**Lossy compression** leverages the fact that many applications do not need every microscopic detail of the original signal. For images, audio, and video, certain changes barely affect human perception in a given usage context. Codec designers balance **bitrate/size** against **distortion**.

Lossy compression is not simply "dropping the last few bytes." Pipelines typically analyze the signal, re-express it in transform coefficients or features, and then **quantize** or discard fine detail prior to lossless entropy coding of the simplified representation.

### 4.1. Simple Quantization Example

Suppose we have four intensity values, each an integer in **0–15**, requiring **4 bits** for exact storage. Original sequence:

```text
Original values:   9   10   11   12
Raw bit count:     4 + 4 + 4 + 4 = 16 bits
```

Divide 0–15 into four bins and store only the **bin index**:

| Input Value | Bin | 2-bit Stored Index | Illustrative Reconstructed Value |
| --- | --- | --- | --- |
| 9 | 8–11 | `10` | 8 |
| 10 | 8–11 | `10` | 8 |
| 11 | 8–11 | `10` | 8 |
| 12 | 12–15 | `11` | 12 |

Now we need only **2 bits per value**, or **8 bits** for all four values under this fixed rule; reconstructed data is `[8, 8, 8, 12]` instead of `[9, 10, 11, 12]`. The four original values cannot be restored exactly from the bin indices: every value from 8 to 11 maps to `10`.

Quantization creates a **many-to-one mapping onto a representative value**. That is precisely where loss occurs. This example illustrates only the 16-vs-8-bit ratio for the values, omitting rule metadata and container costs. Real image/audio codecs use far richer transforms and rarely quantize raw samples directly like this.

### 4.2. Different Forms of Loss

| Data Type | Typically Simplified | Visible/Audible Risks |
| --- | --- | --- |
| Images | High-frequency details, color precision, or transform coefficients | Blurred detail, blocking, ringing, unreadable small text |
| Audio | Components predicted to be masked by perceptual models | Distortion noise, lost transients, unnatural timbre |
| Video | Spatial/temporal detail and inter-frame prediction residuals | Motion smear, macroblocking, banding, lost detail |
| Sensor measurements | Value rounding/quantization | Threshold errors, skewed statistics, missed rare events |

**Acceptability** depends on the task. Web background photos can tolerate subtle imperceptible shifts; document scans with tiny text, medical imaging, CAD drawings, or precision measurement logs have stricter fidelity demands. A transformation that "looks similar" may still erase features needed by downstream analysis or evaluation algorithms.

### 4.3. Common Formats

- **JPEG** is normally lossy image compression using transforms and quantization. Higher quality settings raise file size and cut distortion, yet do not automatically restore the exact original image.
- **MP3, AAC, Opus** are audio codecs commonly used in lossy mode, tuned to perceptual models.
- **WebP, AVIF** support both lossy and lossless modes; file extension alone cannot tell which mode a file uses.
- **PNG** is lossless relative to the image pixel data encoded into the file; preprocessing before PNG encoding may still have lost information.
- A **container format** like MP4 holds streams encoded with various codecs; the container extension alone does not fully describe how each stream is compressed.

### 4.4. Repeated Lossy Re-Encoding Accumulates Distortion

Repeatedly opening a JPEG and re-saving it as JPEG **can** add distortion each generation, depending on codec, parameters, and edits. Never treat "quality 90" as a promise of keeping 90% of information, nor as a uniform unit across different codecs.

For long-term editing, keep a **lossless master or intermediate**, and export lossy versions solely for delivery. Lossy compression is a **deliberate publishing or archival choice**, not a cleanly reversible step.

## 5. Evaluating Effectiveness: Size, Quality, and Cost

Compression outcomes must be evaluated across **multiple dimensions**. Comparing byte counts alone ignores compute costs and distortion affecting the task.

### 5.1. Compression Ratio and Space Savings

Let:

- `S_goc`: original size, in bytes;
- `S_nen`: compressed size, including metadata needed for decoding.

We define:

```text
Compression ratio R = S_goc / S_nen

Space savings (%) = (1 - S_nen / S_goc) × 100%
```

For example, a **1 MiB** (1,048,576 bytes) file shrunk to **256 KiB** (262,144 bytes):

```text
R = 1,048,576 / 262,144 = 4
Savings = (1 - 262,144 / 1,048,576) × 100% = 75%
```

We say the compression ratio is **4:1**, or **75% space savings**. If output exceeds input, `R < 1` and space savings are negative; that happens routinely on short files or incompressible inputs. When `S_goc = 0` or `S_nen = 0`, handle ratio formulas explicitly without dividing by zero.

### 5.2. Reconstruction Quality

For lossy compression, measure the difference between original signal `x` and reconstructed `x̂`. A simple metric for a sequence of `N` numeric values is **mean squared error**:

```text
MSE = (1/N) × Σ (x_i - x̂_i)²
```

In the Section 4 quantization example, `x = [9, 10, 11, 12]` and `x̂ = [8, 8, 8, 12]`:

```text
MSE = (1² + 2² + 3² + 0²) / 4 = 14/4 = 3.5
```

MSE is 0 when compared values match identically, yet it **does not directly measure perceptual quality**. Images may use PSNR or SSIM; audio and video have perceptual metrics or task-based evaluation. Every metric has valid scopes and blind spots. An image scoring well on a general metric can still blur tiny text needed for OCR or skew engineering inspections.

**Rate–distortion** reasoning asks: to shrink bits down to a target budget, how much distortion must be accepted; or to keep distortion below a bound, how many bits are minimally needed under the source model and metric? This is the core mindset of lossy compression.

### 5.3. Execution Costs

| Criterion | Why It Matters |
| --- | --- |
| Compression speed | Affects time to create files, back up, publish, or send data |
| Decompression speed | Affects app startup, media playback, or query latency |
| RAM and CPU | Heavy algorithms may overwhelm constrained devices |
| Energy | Stronger compression may not save battery if CPU cost spikes |
| Latency and streaming | Must balance buffering enough data to compress vs. streaming responsiveness |
| Random access | Block-compressed formats let readers fetch slices without decompressing everything |
| Compatibility | Receivers must have matching codecs, versions, and decode parameters |

The best compression in one environment is not always best in another. A server with spare CPU and a slow link benefits from strong compression; an interactive app needing instant response may favor fast decompression and block-level random access.

## 6. Fundamental Limit: Not Every Bit Sequence Can Shrink

Consider the claim: **"There exists a lossless algorithm that turns every n-bit sequence into a sequence shorter than n bits."** That claim cannot hold for all inputs.

### 6.1. Proof by the Pigeonhole Principle

Assume all input sequences have length exactly `n` bits.

1. The number of distinct inputs is **`2^n`**.
2. The number of output bit strings with length **strictly less than `n`** is:

   ```text
   2⁰ + 2¹ + ⋯ + 2ⁿ⁻¹ = 2ⁿ - 1
   ```

3. A lossless compressor with a deterministic decoder must map **distinct inputs** to **distinct compressed codes**. If two different inputs shared the same compressed code, the decoder could not know which input to restore.
4. Yet there are **`2^n`** inputs and only **`2^n − 1`** shorter outputs. By the **pigeonhole principle**, at least two inputs would collide if every output were shorter.

Hence **no lossless compressor can shorten all length-`n` strings** when outputs must be self-contained for deterministic decoding. Some strings must stay the same length or grow longer (e.g., due to format flags and headers).

**Tiny example:** there are 8 strings of length 3 bits: `000`, `001`, `010`, `011`, `100`, `101`, `110`, `111`. There are only 1 string of 0 bits, 2 strings of 1 bit, and 4 strings of 2 bits, totaling **7** strings shorter than 3 bits. You cannot assign 8 inputs into 7 shorter codes while remaining uniquely invertible.

This argument does **not** say no file can compress or that a class of files cannot shrink dramatically. It simply refutes promising **lossless shrinkage on every input**. If an algorithm shortens many cases, other cases gain nothing or expand.

### 6.2. Why Are "Random" Sequences Hard to Compress?

A string with little structure **detectable by the current encoder** typically has no shorter description than itself. With independent, equally likely 0 and 1 bits, no symbol dominates and no predictive pattern holds; standard compressors struggle to achieve consistent shrinkage.

This does not prove an arbitrary file is "truly random" just because a compressor fails to shrink it. Outcomes depend on algorithm, length, parameters, format overhead, and structure the tool did not exploit.

Data that is **already well compressed** or **encrypted with a sound cipher** resists further shrinking by general-purpose compressors. Running ZIP repeatedly over an already-compressed file often inflates it due to added headers. That reflects reduced exploitable redundancy, not a law claiming previously compressed data can never be compressed further.

## 7. Entropy and Average Compression Limits

The counting argument above applies to **all fixed-length inputs**. Another perspective asks: if symbols follow a **probability distribution**, how short can we expect their average encoding to be?

### 7.1. Shannon Entropy

For a discrete random variable `X` taking values `x_i` with probabilities `p_i`, entropy is:

```text
H(X) = -Σ p_i × log₂(p_i)   [bits/symbol]
```

Zero-probability terms contribute 0 by limit convention. Entropy measures **average uncertainty** about the symbol prior to observation under the chosen probability model; it is **not a measure of meaning or business value**.

Example source emitting `A` with probability `0.75` and `B` with probability `0.25`:

```text
H(X) = -0.75 log₂(0.75) - 0.25 log₂(0.25)
     ≈ 0.811 bits/symbol
```

If both symbols are equally likely (`0.5` and `0.5`), entropy equals **1 bit/symbol**. Skewed distributions have lower entropy and offer opportunities for tighter average encoding when exploited.

### 7.2. Entropy Does Not Mean Every Symbol Stores in 0.811 Bits

With a **prefix code decoding each A/B symbol individually**, every symbol requires at least one bit in this two-symbol case, even though entropy is roughly `0.811`. When encoding **multi-symbol blocks** or using suitable entropy coders, the **average bits per symbol** can approach entropy under theoretical conditions.

Precise statement: for a memoryless source with known distribution, entropy is the **lower bound on average bits per symbol** of any uniquely decodable lossless code under an ideal encoding model. Real algorithms also incur **overhead for code tables, probability models, headers, and finite length**. For sources with inter-symbol dependencies, consider dependency structure or **entropy rate**, not single-symbol marginal entropy alone.

Never apply `H(X)` mechanically to one specific file and declare "this is the absolute minimum compressed size." Entropy depends on the **probability model**; an individual file may have special structure, and a given compressor may not reach the bound.

### 7.3. Entropy, Randomness, and Compressibility

| Situation | Reasonable Expectation | Limit of Expectation |
| --- | --- | --- |
| Data with long repeated runs | RLE/LZ can be effective | Must count code overhead and run structure |
| Strongly skewed symbol probabilities | Entropy coding can cut average length | Requires accurate frequency/source model |
| Nearly independent, equiprobable bits | Hard to shrink on average losslessly | Does not prove every individual string is incompressible |
| Already compressed or well encrypted | Usually little further gain | Exceptions exist depending on data/codec/format |
| Distortion permitted | Can cut bits far further via quantization and perceptual models | Exact original recovery no longer guaranteed |

The boundary between **lossless** and **lossy** compression thus matters deeply: permitting loss means we no longer have to distinguish every distinct input at the output, shifting analysis to acceptable distortion models.

## 8. Choosing a Compression Strategy by Use Case

Start by asking: **does the receiver need exact recovery at the defined level?**

```mermaid
flowchart TD
    A["Identify object to preserve"] --> B{"Need exact recovery?"}
    B -- "Yes" --> C["Choose lossless compression"]
    B -- "No" --> D["Define acceptable distortion"]
    D --> E["Choose lossy codec and quality metric"]
    C --> F["Test on representative data"]
    E --> F
    F --> G["Measure size, speed, RAM, and quality"]
    G --> H{"Meets contract and resource limits?"}
    H -- "No" --> I["Adjust codec, level, or scope"]
    I --> F
    H -- "Yes" --> J["Deploy in pipeline and monitor"]
```

### Real-World Cases

| Case | Suggested Choice | Reason |
| --- | --- | --- |
| Database backups, source code, e-invoices | Lossless | A single altered byte can break structure, alter math, or invalidate records |
| Forensic audit logs | Lossless, preserving context | Must recover exact records and trace provenance/timestamps |
| Product photos for web display | Suitable lossy codec | Prioritizes size/UX, while checking text and key details |
| UI screenshots with crisp text and lines | Often test PNG or lossless WebP/AVIF | Artifacts near text edges show easily; measure on real images |
| Archiving master audio for long-term editing | Lossless like FLAC for source PCM | Preserves samples for post-production |
| Streaming audio/video | Usually lossy codecs | Bandwidth and latency dominate; tune quality per device and content |
| Sensor readings for precision calculation | Lossless or approved bounded quantization | Small errors can flip threshold decisions or scientific results |

**No single codec is best for all data.** Before deciding, benchmark on **representative samples** and check format support. A file of a few dozen bytes may expand when headers are added, even with an algorithm that shines on large files.

## 9. Connections to Operating Systems, Networks, and Databases

### 9.1. Network Data Transfer

In HTTP, a response can carry `Content-Encoding: gzip` to signal compressed content requiring matching decompression, while `Content-Type` describes the underlying media type at the relevant layer. If a server sends gzipped JSON, the client must decompress gzip before parsing JSON.

```text
JSON object
  → UTF-8 bytes
  → gzip compression
  → network transmission
  → gzip decompression
  → UTF-8 decoding
  → JSON parsing
  → data object
```

**Transfer time** can drop when compression sends fewer bytes, yet total latency also depends on compression/decompression CPU, bandwidth, packet sizing, and network latency. Smaller compressed output does not automatically guarantee a faster overall HTTP request.

### 9.2. Files and Operating Systems

A filesystem can support transparent compression: applications read **decompressed bytes**, while storage manages compressed representations. Backup tools can add file- or block-level compression. In both cases, reads/writes still incur memory, CPU, and device I/O costs.

Large compressed streams usually need **block-based** or **streaming** strategies to bound RAM and process incrementally. If an archive must decompress from byte 0 just to read a slice in the middle, random access can be far slower than indexed block formats.

### 9.3. Databases and Data Structures

A column with many repeated values, like status codes or country codes, fits **dictionary encoding**; monotonically rising timestamps fit **delta encoding**; consecutive identical values fit **RLE**. Sort order and column types strongly impact compression ratio.

However, databases care about more than size. Consider **selective queries, updates, random reads, page/block decompression, and transactional consistency**. Tightly compressing an entire file can make single-record lookups expensive if huge blocks must be decompressed.

### 9.4. Order of Compression and Encryption

Well-encrypted data looks unpredictable to general compressors, so pipelines typically **compress before encrypting** when appropriate. However, in protocols mixing secrets with attacker-controlled input, **compressed length** can inadvertently leak secrets; designs may avoid shared compression contexts or mitigate this per threat model.

Compression and encryption serve **two different purposes**: compression shrinks representation; encryption protects confidentiality cryptographically. "Compressed and hard to read" is not encrypted security.

## 10. Integrity and Safety During Decompression

### 10.1. Verifying Recovered Data

To confirm a lossless round-trip on byte sequences, a straightforward test is:

```python
import gzip

original = b"hello hello hello" * 100
compressed = gzip.compress(original)
restored = gzip.decompress(compressed)

assert restored == original
```

For huge files, compare **cryptographic hashes of the exact byte sequences** before compression and after decompression (e.g., SHA-256), ensuring both hashes cover the intended content. Hashing **detects discrepancies with very high probability** without holding both files in memory; it does not replace provenance authentication or anti-tampering without proper security design.

Internal format checksums detect accidental transit/storage corruption as designed; checksums **do not equal** digital signatures or publisher authentication.

### 10.2. Small Compressed Input Can Mean Huge Decompressed Output

Highly repetitive content can compress tiny yet expand into enormous data. **Compression bombs** (or **decompression bombs**) can exhaust memory, disk, or CPU if unpacked without limits.

For compressed inputs from untrusted sources, enforce:

- Limits on **decompressed size** and total allowed resource consumption.
- Limits on **processing time**, item/file counts, and archive nesting depth.
- Clean error handling when data is corrupted, truncated, or exceeds limits.
- Output path validation when unpacking archives so files cannot write outside the target directory.

`rle_decode` in Section 3 uses `max_output` to cap reconstructed bytes. That is only an illustrative guard, not a substitute for full time, item-count, and filesystem write controls in production systems.

## 11. Common Misconceptions

| Claim | Issue | Accurate Understanding |
| --- | --- | --- |
| "Compressing always makes files smaller" | On incompressible data, headers and codes can expand files | Measure actual post-compression size |
| "Lossless never loses any metadata" | Format conversions can alter metadata or color profiles outside the codec's preserved target | Identify the exact object and scope preserved |
| "Converting JPEG to PNG makes it sharp like the original" | Information lost during JPEG encoding cannot self-restore | PNG only preserves pixels fed into it at conversion time |
| "Zipping a second time keeps shrinking size" | Compressed files retain little exploitable redundancy | May fail to shrink or grow larger |
| "Entropy 0.8 means every symbol stores in 0.8 bits" | Entropy is an average source bound; per-symbol codes face integer limits | Consider block/source coding and overhead |
| "No algorithm can compress a specific random bit string" | No algorithm can shrink *all* strings; individual strings can still have short codes in some system | Distinguish universal guarantees from single cases |
| "Quality 90 means keeping 90% of data" | Quality scales vary by codec, not percentage of data kept | Use quality metrics and task-specific inspection |
| "Compressing a file encrypts it" | Compression provides no confidentiality protection | Use proper encryption and authentication when needed |

## 12. Practice Exercises

### Exercise 1 — Predicting RLE Output

Using two-byte `(count, value)` run encoding, predict the compressed size for:

1. `b"AAAAAAAAAA"` (10 identical bytes).
2. `b"ABCDEFGH"` (8 distinct bytes).
3. `b"AAABBBCCC"` (three runs of three bytes each).

**Reference answer:** **2**, **16**, and **6** bytes respectively, excluding headers. In the second case, RLE doubles size because every single byte still needs a pair.

### Exercise 2 — Computing Compression Ratio

An 800 KiB file compresses down to 200 KiB. Compute the compression ratio and space savings percentage. If the 200 KiB file grows to 204 KiB when compressed a second time, did the second pass reduce size?

**Reference answer:** first pass **4:1**, saving **75%**. The second pass **grew by 4 KiB** relative to its input, offering no space benefit.

### Exercise 3 — Choosing Compression by Data Contract

For each item, choose **must be lossless** or **lossy may be considered**, and explain why:

- Backup of software source code.
- Cover banner image for a web article.
- File containing student exam grading results.
- Sensor logs used for safety-threshold detection.

**Hint:** source code and exam results require exactness; cover banners can accept distortion if visual standards hold; for sensors, define acceptable error and threshold risks before allowing any lossy quantization.

### Exercise 4 — Limits of Compressibility

Why cannot a lossless compressor turn **every 4-bit string** into a string shorter than 4 bits? Count inputs and outputs of length 0, 1, 2, or 3 bits.

**Answer:** there are **16** input strings, whereas shorter codes total `1 + 2 + 4 + 8 = 15`. You cannot map 16 inputs into 15 codes and still decode uniquely.

### Exercise 5 — Entropy and Distribution

Compare two `A/B` symbol sources:

- Source I: `P(A)=P(B)=0.5`.
- Source II: `P(A)=0.9`, `P(B)=0.1`.

Which source has lower entropy and better average compression prospects if the encoder knows the distribution?

**Hint:** Source II has entropy roughly **0.469 bits/symbol**, lower than Source I's **1 bit/symbol**. Do not infer that each individual A or B symbol encodes in under one bit using a single-symbol prefix code.

### Exercise 6 — Identifying the Object to Preserve

Someone receives a JPEG with compression artifacts, converts it to PNG, and announces "it's saved lossless now so it's back to original." Point out the logical flaw and propose a workflow when preserving signals for repeated editing.

**Hint:** PNG preserves the **JPEG-decoded image** losslessly, without restoring previously lost details. Retain high-quality originals or lossless intermediates, exporting lossy JPEG/WebP/AVIF only for delivery.

### Exercise 7 — Network Data Transfer

An application sends a 2 KiB JSON payload. Enabling gzip shrinks the body to 900 bytes while adding compression/decompression time. List what must be measured to know whether total response time decreases.

**Hint:** measure compression time, decompression time, effective bandwidth, network latency, CPU load, and full response size including relevant protocol headers. Outcomes are environment-dependent and cannot be concluded from payload bytes alone.

## 13. Checklist Before Choosing Compression

1. **Target to preserve:** must we restore original bytes, pixels/samples, or merely task-sufficient quality?
2. **Accuracy:** what distortion is acceptable, in which parts of the data, and by which metric?
3. **Source traits:** are there repeated runs, skewed frequencies, inter-symbol dependencies, or already-compressed data?
4. **Overhead:** does compressed size account for headers, code tables, dictionaries, and decode metadata?
5. **Performance:** do compression/decompression speed, RAM, CPU, latency, energy, and random access fit constraints?
6. **Compatibility:** can receivers decode the exact codec, version, parameters, and data model?
7. **Verification:** has decompressed output been checked against the target to preserve, or verified against quality criteria?
8. **Safety:** are decompression resource limits enforced and sensitive payloads protected throughout storage/transit?

**Key takeaway:** lossless compression seeks a **shorter representation with exact recovery**; lossy compression shrinks size further by **allowing distinct values to collapse onto shared representatives**, trading accuracy for space. Mathematically, no algorithm can shorten **all** bit strings while keeping every string uniquely decodable. Compression choices must always start from **data traits, recovery contracts, quality requirements, and system costs**.
