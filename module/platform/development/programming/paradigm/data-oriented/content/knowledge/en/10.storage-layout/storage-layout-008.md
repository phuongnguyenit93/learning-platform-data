# Representing Text, Categorical Codes, and Lookup Tables

> **Chapter:** Storage Layout  
> **Module:** DATA_ORIENTED_PROGRAMMING — representing data with explicit contracts, minimizing uncontrolled mutable state, and separating processing from data models; evaluating memory layout, *locality*, ECS, batch processing, and SIMD based on workloads and measurements.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **display text**, **identifiers**, **categorical values**, and **in-memory integer codes** without conflating their business semantics.
2. Explain the differences between Unicode strings, UTF-8 encoding, JavaScript UTF-16 code units, *code points*, and *grapheme clusters*.
3. Choose text representations: inline strings in records, byte pools with offsets, or dictionaries referenced by codes.
4. Design **dictionary encoding** for low-cardinality fields with explicit rules for `null`, unknown values, and out-of-contract values.
5. Build **lookup tables** mapping codes to labels and labels to codes, properly handling versioning and code stability.
6. Write TypeScript examples using `Map`, `Uint8Array`, `Uint16Array`, `Uint32Array`, `TextEncoder`, and `TextDecoder`.
7. Estimate costs of footprint, allocations, lookups, conversions, and updates; balance memory savings, readability, and speed.
8. Test integrity across encode/decode, dictionary versioning, record reordering, Unicode edge cases, and untrusted input.

## 2. Problem: One String Type, Many Roles

Suppose an application manages one million inventory items. Each record has:

```ts
type StockItem = Readonly<{
  itemId: string;
  sku: string;
  title: string;
  category: string | null;
  status: "active" | "paused" | "archived";
  quantity: number;
}>;
```

The fields look similar because most are typed as strings, yet their roles differ sharply:

| Field | Role | Common usage |
| --- | --- | --- |
| `itemId` | Entity identifier | Exact lookup, updates, maintaining links |
| `sku` | Business code | Search, reconciliation with external systems |
| `title` | Free-form text | Display, full-text search |
| `category` | Nullable categorical value | Filtering, grouping, statistics, indexing |
| `status` | Finite state set | Conditional checks, filtering, branching |
| `quantity` | Numeric data | Bulk calculations |

Keeping everything as string-bearing objects can be very readable and plenty fast. However, when scanning millions of records by `status` or `category`, repeatedly reading strings can inflate storage, lookup, or scan costs; at that point, a tighter representation may be worth considering.

**Never turn all strings into numbers just to "optimize."** Identifiers, display labels, and categories obey different contracts. Determine each field's role before changing its representation.

### 2.1. Three Representation Levels

```mermaid
flowchart LR
    A["API / JSON: meaningful strings"] --> B["Validate + normalize"]
    B --> C["Domain model: ID, category, status"]
    C --> D["Compute layout: codes, offsets, typed arrays"]
    D --> E["Filter / group / compute"]
    E --> F["Decode for display / JSON output"]
```

In Data Oriented Programming, the **logical model** states what is valid; **storage layout** decides where bits and bytes live; **processing** consumes data under a clear contract. All three layers need not share the same shape.

## 3. Definitions: Text, Identifier, Category, and Code

### 3.1. Text

Text such as product names, descriptions, or addresses can:

- Vary widely in length.
- Contain Unicode, Vietnamese diacritics, emoji, whitespace, and punctuation.
- Change relatively frequently.
- Have an open value domain; nearly every record may differ.

For this kind, dictionary encoding pays off noticeably only when **values repeat heavily** or the workload truly requires a text-indexed lookup.

### 3.2. Identifier

`itemId`, `sku`, or order numbers may look numeric, yet should not blindly become numbers:

```text
"000123" ≠ "123" if leading zeros are part of the string code.
"01-A" ≠ "1-A" if they are two distinct valid codes.
```

Identifiers require uniqueness, stability, validity scope, normalization rules, and matching rules. Across APIs, **external codes** need stable contracts. A short internal integer acting as an array slot index can shift and must never leak as a business identifier.

### 3.3. Categorical Value

`status` accepting only `"active"`, `"paused"`, `"archived"` is a *closed domain*. `category` may be an open domain, yet the count of distinct values is usually far smaller than the record count.

Categorical values suit:

- Equality filtering.
- Grouping and counting.
- Indexing or bitmaps.
- Encoding as small integers for dense scans.
- Label lookup via tables.

### 3.4. Codes Have Two Levels

| Code type | Example | Stability |
| --- | --- | --- |
| **Business or protocol code** | `"active"`, `"SKU-001"`, `"VND"` | Must remain stable per contract/version |
| **Compression code or dictionary index** | `0`, `1`, `2` used within a batch | May only be meaningful within **one dataset / dictionary version** |

If dataset A assigns code 1 to `"active"` while dataset B assigns code 1 to `"paused"`, merging their code columns directly corrupts results. **Dictionary indexes are not semantic identifiers** unless bound to the same dictionary or fixed codebook rules.

## 4. Unicode Text Does Not Mean One Character Equals One Byte

Strings in TypeScript/JavaScript use **UTF-16 code units** at the language level. When persisted or sent as UTF-8, byte length differs.

Example:

```ts
const text = "Cà phê";
console.log(text.length); // 6 UTF-16 code units

const bytes = new TextEncoder().encode(text);
console.log(bytes.length); // 8 UTF-8 bytes

const emoji = "🚀";
console.log(emoji.length); // 2 UTF-16 code units
console.log(new TextEncoder().encode(emoji).length); // 4 bytes
```

A visible character can also span multiple Unicode code points. For instance, `"e\u0301"` is `e` followed by a combining acute accent; readers see one character cluster while the string holds multiple code points.

Distinguish carefully:

| Concept | Unit | When it matters |
| --- | --- | --- |
| `string.length` in JS | UTF-16 code units | String indexing, certain runtime limits |
| Unicode code point count | Unicode code points | Code-point-level character validation |
| Grapheme cluster count | User-perceived characters | Display length, slicing text by "character" |
| `TextEncoder.encode(...).length` | UTF-8 bytes | Payload/file/network limits, buffer allocation |

**Never** use `string.length` to estimate exact UTF-8 byte counts, or slice arbitrarily mid-byte-sequence expecting valid text.

### 4.1. UTF-8 Encoding and Decoding

```ts
const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", { fatal: true });

const original = "Product 🚀";
const encoded: Uint8Array = encoder.encode(original);
const restored = decoder.decode(encoded);

console.log(restored === original); // true for this valid string
```

`fatal: true` makes the decoder throw on malformed UTF-8 byte sequences instead of silently inserting replacement characters. This matters when checking files or network payloads under strict encoding contracts.

**Note on unusual strings:** JavaScript strings can contain unpaired surrogates. `TextEncoder` replaces them with `U+FFFD`, so it does not round-trip arbitrary malformed UTF-16 code units losslessly. If a contract requires exact UTF-16 code-unit fidelity, define a dedicated policy; for valid Unicode text, UTF-8 is the standard interchange choice.

### 4.2. Unicode Normalization and String Comparison

Two strings can look identical yet have different code-point sequences:

```ts
const composed = "\u00E9"; // é, single code point
const decomposed = "e\u0301"; // e + combining acute

console.log(composed === decomposed); // false
console.log(
  composed.normalize("NFC") === decomposed.normalize("NFC")
); // true
```

Deciding on NFC, NFKC, case folding, trimming, or preserving verbatim is a **contract rule**. Never arbitrarily normalize identifiers or legal names if doing so could merge two values meant to remain distinct.

### 4.3. Input Bounds and Safety

For untrusted data, bound:

- UTF-8 bytes in a request/file.
- Maximum bytes or characters per field.
- Number of elements and strings in a batch.
- Maximum length of any text value.
- Valid syntax/character set for categorical codes and identifiers.

Display names may allow broad Unicode; SKUs may enforce a strict pattern like `^[A-Z0-9-]{1,32}$`. Those are two different policies—do not share one regex across every field.

## 5. Three Layouts for Text Data

### 5.1. Inline Strings per Record

```ts
const rows = [
  { itemId: "I1", category: "food", title: "Coffee" },
  { itemId: "I2", category: "food", title: "Green Tea" },
  { itemId: "I3", category: "tools", title: "Hammer" }
];
```

Pros: readable, ergonomic for APIs and business logic, easy to debug. Cons can include many objects, references, runtime overhead, and scattered memory accesses when scanning huge datasets.

Never assume three `"food"` strings allocate three separate copies in every JS engine. Runtimes may intern, optimize, or share certain strings. Measure real memory on your target runtime and workload.

### 5.2. Byte Pool Plus Offsets (*offsets + values*)

Store all UTF-8 bytes contiguously in one `Uint8Array`, using `offsets` to locate each string's slice:

```text
texts: ["An", "Cà", "B"]

UTF-8 bytes:
  [ A n | C à | B ]
    2      3    1      (byte count)

offsets:
  [0, 2, 5, 6]

String i resides in:
  bytes[offsets[i] ... offsets[i+1])
```

This fits passing/storing many strings in columnar layouts, cutting intermediate objects, or managing memory in buffers. In return, fetching string `i` reads offsets and decodes bytes; updating a string to a different length may require building a new buffer or a more complex layout.

### 5.3. Dictionary Codes (*dictionary encoding*)

When `category` has very few distinct values relative to record count:

```text
categories:
  ["food", "food", "tools", null, "food"]

dictionary:
  0 = null (sentinel)
  1 = "food"
  2 = "tools"

codes:
  [1, 1, 2, 0, 1]
```

Instead of reading strings on every row, a filter loop compares integers. Only when outputting JSON or rendering UI do you resolve labels from the dictionary.

**The two representations target different problems**: byte pools shine for variable-length free text; dictionary encoding shines for repeated values. They can even combine: dictionary labels themselves can sit in a single UTF-8 byte pool.

## 6. Is a Field Worth Dictionary Encoding?

Distinguish two counts:

- **Row count `N`:** number of stored elements.
- **Distinct value count `K` (*cardinality*):** number of unique labels in a column.

Examples:

| Column | N | K (hypothetical) | Notes |
| --- | ---: | ---: | --- |
| `status` | 1,000,000 | 3 | Strong candidate for small integer codes |
| `category` | 1,000,000 | 100 | Heavy value repetition |
| `countryCode` | 1,000,000 | ~200 | Usually controlled value domain |
| `sku` | 1,000,000 | 950,000 | Few duplicates; dictionary yields little gain |
| `title` | 1,000,000 | 800,000 | Must measure; lookup and updates can be costly |
| `itemId` | 1,000,000 | 1,000,000 | Every ID unique; prioritize lookup/identity contracts |

These figures are **hypothetical data for analysis**, not universal product defaults.

### 6.1. Footprint Estimation

For a column with `N` rows, `K` distinct values, and fixed code width `w` bytes:

\[
M_{\mathrm{dictionary}} \approx N \times w
+ M_{\mathrm{labels}} + M_{\mathrm{lookup}}
\]

Where:

- `N × w` is the code array size.
- `M_labels` is the bytes/objects storing distinct labels.
- `M_lookup` is the label ↔ code lookup overhead (if retained).

If 1 million rows use `Uint16Array`, the codes column alone needs around:

\[
1,000,000 \times 2 = 2,000,000\ \text{bytes}
\]

Excluding dictionary, Maps, other tables, and runtime overhead. This is the **code array** size, not a claim that total system memory is 2 MB.

In JavaScript, string arrays may intern/share values or use varying internal representations. Do not assume "saves N × string length" without measuring.

### 6.2. When K Approaches N

If nearly every string is unique, the dictionary must store almost all strings *plus* the code array. Space savings disappear. A byte pool + offsets, a direct string array, or native storage may fit better.

### 6.3. Read vs. Update Frequency

Dictionary encoding helps workloads that:

- Scan millions of codes for filtering/grouping.
- Query the same labels repeatedly.
- Are relatively static or batch-loaded.
- Decode labels only for final display.

Conversely, when continuously adding labels, renaming labels, or merging multi-source data, dictionary management and remapping overhead can be substantial. Measure the entire pipeline, not just a single code-comparison loop.

## 7. Fixed Categorical Codes: Version-Stable Contracts

For a three-value business status, you can assign stable codes:

| Code | Status | Meaning |
| ---: | --- | --- |
| 0 | `null` or unset (if contract permits) | Reserved sentinel |
| 1 | `active` | Active |
| 2 | `paused` | Paused |
| 3 | `archived` | Archived |

If `status` is required, do not accept `0` as a valid status; encountering `0` in input should raise an error or be confined strictly to an internal sentinel.

### 7.1. Explicit Domain Types

```ts
type Status = "active" | "paused" | "archived";

const STATUS_TO_CODE: Readonly<Record<Status, number>> = {
  active: 1,
  paused: 2,
  archived: 3
};

const CODE_TO_STATUS: readonly (Status | null)[] = [
  null, "active", "paused", "archived"
];
```

This forms a stable code system **only if** all parties honor the contract and never repurpose meanings. Never treat auto-numbered `enum` members as a permanent storage format unless numeric values are explicitly pinned.

### 7.2. Decoding Under an Explicit Policy

```ts
function decodeStatusCode(value: number): Status {
  if (!Number.isInteger(value) ||
      value < 1 || value >= CODE_TO_STATUS.length) {
    throw new RangeError("Unsupported status code");
  }

  const result = CODE_TO_STATUS[value];
  if (result === null || result === undefined) {
    throw new RangeError("Invalid status code");
  }
  return result;
}
```

An unsupported code **must never silently fall back to `active`**. For log streams, you may quarantine it to reprocess after upgrading the decoder; for state-change commands, reject execution.

### 7.3. When an "Unknown" Value Is Needed

There are at least three distinct concepts:

1. **Missing data:** no status supplied, or `null`.
2. **Valid `"unknown"` status:** if the business domain explicitly defines it.
3. **Code unsupported by this version:** receiver does not know how to interpret the value.

Never lump all three into code 0 unintentionally. When an older program sees code 4 from a newer program, that is not "missing status"; it is **an out-of-contract value for the older version**.

## 8. Dynamic Dictionary Encoding for Categories

For `category`, the value set can grow with the data. We use a per-dataset dictionary where:

- Code `0` is reserved for `null`.
- Valid labels start at code `1`.
- Empty labels are rejected.
- Labels are normalized per application policy.
- With `Uint16Array`, max valid code is `65535`.

### 8.1. Data Types

```ts
type ItemForEncoding = Readonly<{
  itemId: string;
  category: string | null;
}>;

type PackedCategories = Readonly<{
  codes: Uint16Array;
  dictionary: ReadonlyArray<string>;
}>;
```

`dictionary[0]` is reserved in this example and never decoded as a category. A small string array keeps the code simple; for huge dictionaries, labels themselves can live in a UTF-8 byte pool.

### 8.2. Encoding

```ts
function packCategories(
  items: readonly ItemForEncoding[]
): PackedCategories {
  const codes = new Uint16Array(items.length);
  const dictionary: string[] = [""]; // Code 0 reserved for null.
  const codeByName = new Map<string, number>();

  for (let i = 0; i < items.length; i++) {
    const rawCategory = items[i].category;

    if (rawCategory === null) {
      codes[i] = 0;
      continue;
    }

    // Assumes runtime input validation already ensured
    // category is string | null.
    const name = rawCategory.trim();

    if (name.length === 0 || name.length > 64) {
      throw new RangeError("category length must be 1..64");
    }

    let code = codeByName.get(name);
    if (code === undefined) {
      const nextCode = dictionary.length;

      if (nextCode > 0xFFFF) {
        throw new RangeError("Dictionary exceeds 65535 labels");
      }

      code = nextCode;
      dictionary.push(name);
      codeByName.set(name, code);
    }

    codes[i] = code;
  }

  return {
    codes,
    dictionary: Object.freeze(dictionary.slice())
  };
}
```

Key details:

- A `Set` or `Map` label lookup avoids duplicate entries.
- Codes start at 1, avoiding collision with sentinel 0.
- Codes never exceed `Uint16` bounds; no silent truncation or wrapping.
- The returned dictionary is read-only at the interface, while `codes` as a typed array can still have elements mutated at runtime—define ownership explicitly.
- Codes are assigned in **first-seen label order**, so they have meaning only within this dataset unless a shared dictionary strategy exists.

### 8.3. Decoding

```ts
function categoryAt(
  packed: PackedCategories,
  index: number
): string | null {
  if (!Number.isSafeInteger(index) ||
      index < 0 || index >= packed.codes.length) {
    throw new RangeError("Invalid index");
  }

  const code = packed.codes[index];
  if (code === 0) return null;

  const label = packed.dictionary[code];
  if (label === undefined) {
    throw new Error("Code missing from dictionary");
  }

  return label;
}

const source: ItemForEncoding[] = [
  { itemId: "I1", category: "food" },
  { itemId: "I2", category: "food" },
  { itemId: "I3", category: "tools" },
  { itemId: "I4", category: null }
];

const packed = packCategories(source);

console.log(Array.from(packed.codes)); // [1, 1, 2, 0]
console.log(categoryAt(packed, 2)); // "tools"
console.log(categoryAt(packed, 3)); // null
```

### 8.4. Code 1 Is Not Fixed Across Two Datasets

```ts
const a = packCategories([
  { itemId: "A1", category: "food" },
  { itemId: "A2", category: "tools" }
]);

const b = packCategories([
  { itemId: "B1", category: "tools" },
  { itemId: "B2", category: "food" }
]);

// a.codes[0] === 1 yet a.dictionary[1] === "food"
// b.codes[0] === 1 yet b.dictionary[1] === "tools"
```

**Never** compare `a.codes[i]` with `b.codes[j]` as if they shared one codebook. To merge two batches:

1. Decode each code back to its label and re-encode with a shared dictionary; or
2. Build a translation table `oldCode → unifiedCode`; or
3. Use a managed, versioned shared dictionary from the start.

If you need cross-service stable codes, use a fixed business code (`categoryId`) and treat dictionary indexes purely as a physical compression detail.

## 9. Lookup Tables from Code to Label and Back

A **lookup table** maps keys or codes to associated information.

You may need both directions:

```text
Code → label
  1 → "food"
  2 → "tools"

Label → code
  "food" → 1
  "tools" → 2
```

When codes are small dense integers, an array handles code-to-label lookup by index:

```ts
const labelsByCode = ["", "food", "tools"];
const name = labelsByCode[2]; // "tools"
```

For string-keyed lookups, use a `Map`:

```ts
const codeByLabel = new Map<string, number>([
  ["food", 1],
  ["tools", 2]
]);

console.log(codeByLabel.get("food")); // 1
console.log(codeByLabel.get("unknown")); // undefined
```

Do not treat `undefined` as code 0 when code 0 means `null`. **Label not found** in the current dictionary differs from **category value is actually null**.

### 9.1. ID Lookup Differs from Dictionary Compression

A table such as:

```ts
type Category = Readonly<{
  id: string;
  code: string;
  displayNameVi: string;
}>;

const categoriesById = new Map<string, Category>();
```

holds **business reference data**. IDs and codes may need cross-system stability. By contrast, `dictionary[1]` in a batch is a local compression code. Both can coexist:

```text
categoryId (durable) → Category metadata
dictionaryCode (local) → categoryId
```

This lets internal scans use small integers while APIs continue exchanging meaningful durable codes.

### 9.2. Localization Should Not Change Identifiers

Suppose a category has stable ID `"CAT-FOOD"`:

```text
ID: CAT-FOOD
Vietnamese name: Thực phẩm
English name: Food
Display name may vary by locale
```

Never use `"Thực phẩm"` as the sole linking key if the system supports multiple languages or display renames. Separating keys/IDs from labels preserves referential integrity.

## 10. Representing Variable-Length Text with UTF-8 + Offsets

For free-form text, dictionary encoding rarely helps because values seldom repeat. An alternative packs bytes contiguously alongside offsets.

### 10.1. Column Contract

Represent a `(string | null)[]` list via:

- `bytes: Uint8Array` — concatenated non-null UTF-8 strings.
- `offsets: Uint32Array` — length `N + 1`; entry `i` spans `[offsets[i], offsets[i+1])`.
- `valid: Uint8Array` — `1` if the element is a string (including empty string), `0` if `null`.

`valid` cleanly separates **`null`** from **empty string**: both occupy zero bytes yet carry distinct semantics.

### 10.2. Packing Function

```ts
type PackedText = Readonly<{
  bytes: Uint8Array;
  offsets: Uint32Array;
  valid: Uint8Array;
}>;

function packText(
  values: readonly (string | null)[]
): PackedText {
  const encoder = new TextEncoder();

  // Each element is encoded exactly once.
  const encoded = values.map((value) =>
    value === null ? null : encoder.encode(value)
  );

  let totalBytes = 0;
  for (const entry of encoded) {
    totalBytes += entry === null ? 0 : entry.length;
    if (totalBytes > 0xFFFFFFFF) {
      throw new RangeError(
        "Total bytes exceed Uint32 offset range"
      );
    }
  }

  const bytes = new Uint8Array(totalBytes);
  const offsets = new Uint32Array(values.length + 1);
  const valid = new Uint8Array(values.length);

  let cursor = 0;
  offsets[0] = 0;

  for (let i = 0; i < encoded.length; i++) {
    const entry = encoded[i];

    if (entry !== null) {
      valid[i] = 1;
      bytes.set(entry, cursor);
      cursor += entry.length;
    }

    offsets[i + 1] = cursor;
  }

  return { bytes, offsets, valid };
}
```

In production, add element-count/byte limits and check resource budgets **before allocating**. `Uint32Array` offsets top out at `2^32 - 1`; larger buffers require segmentation or wider offset formats where supported.

### 10.3. Decoding a Single Element

```ts
function textAt(
  column: PackedText,
  index: number
): string | null {
  if (!Number.isSafeInteger(index) ||
      index < 0 || index >= column.valid.length) {
    throw new RangeError("Invalid index");
  }

  const state = column.valid[index];

  if (state === 0) return null;
  if (state !== 1) {
    throw new Error("Invalid validity flag");
  }

  const start = column.offsets[index];
  const end = column.offsets[index + 1];

  if (
    start === undefined ||
    end === undefined ||
    start > end ||
    end > column.bytes.length
  ) {
    throw new Error("Invalid offsets");
  }

  const decoder = new TextDecoder(
    "utf-8",
    { fatal: true }
  );

  return decoder.decode(column.bytes.subarray(start, end));
}

const column = packText(["An", "Cà", "", null]);

console.log(column.offsets.length); // 5
console.log(textAt(column, 0)); // "An"
console.log(textAt(column, 2)); // "" (empty string)
console.log(textAt(column, 3)); // null
```

### 10.4. Text-Column Invariants

For `N` elements:

1. `offsets.length === N + 1`.
2. `valid.length === N`.
3. `offsets[0] === 0`.
4. `offsets[i] <= offsets[i+1]` for all `i`.
5. `offsets[N] === bytes.length`.
6. Every `valid[i]` is strictly `0` or `1`.
7. When `valid[i] === 0`, you can enforce `offsets[i] === offsets[i+1]` so null entries occupy zero bytes.
8. Every slice with `valid[i] === 1` must decode as valid UTF-8 if the format is strict.

When loading from files/networks, **validate all invariants** before random column reads. Internal packers produce compliant buffers, whereas external buffers can be malformed or truncated.

### 10.5. Approximate Memory

For `N` strings totaling `B` UTF-8 bytes:

\[
M_{\mathrm{packed}} \approx B + 4(N+1) + N
\]

This counts the raw bytes of the three typed arrays (`bytes`, `offsets`, `valid`) with 1 byte per validity flag. It omits object/`ArrayBuffer` headers, intermediate `encoded` arrays during construction, GC, alignment, and decoded output strings.

A true bit-packed validity bitmap takes roughly `ceil(N/8)` bytes instead of `N` bytes, at the cost of bit-level access logic. Pick according to optimization needs and testability.

## 11. Combining Dictionary Encoding with Columnar Layout

Across one million records, a program can combine:

- `itemId`: ID list or lookup table.
- `categoryCode`: `Uint16Array` with dictionary.
- `statusCode`: `Uint8Array` with fixed codebook.
- `quantity`: `Uint16Array` if contract caps quantity at 65,535.
- `title`: UTF-8 byte pool + offsets.
- A Map from ID to row index when fast ID lookup is needed.

### 11.1. In-Memory Model

```ts
type StockColumns = Readonly<{
  itemIds: ReadonlyArray<string>;
  category: PackedCategories;
  titles: PackedText;
  statusCode: Uint8Array;
  quantity: Uint16Array;
}>;

function rowCount(data: StockColumns): number {
  const n = data.itemIds.length;

  if (
    data.category.codes.length !== n ||
    data.titles.valid.length !== n ||
    data.statusCode.length !== n ||
    data.quantity.length !== n
  ) {
    throw new Error("Columns have mismatched lengths");
  }

  return n;
}
```

All columns must share the **same row count** and preserve row alignment. Index `i` in every column must describe **the same item**; otherwise quantities and statuses silently attach to wrong IDs.

### 11.2. Building from Validated Domain Rows

```ts
type StockRow = Readonly<{
  itemId: string;
  category: string | null;
  title: string;
  status: Status;
  quantity: number;
}>;

function packStockRows(
  rows: readonly StockRow[]
): StockColumns {
  const category = packCategories(rows);
  const titles = packText(rows.map((row) => row.title));
  const statusCode = new Uint8Array(rows.length);
  const quantity = new Uint16Array(rows.length);

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];

    if (
      !Number.isSafeInteger(row.quantity) ||
      row.quantity < 0 ||
      row.quantity > 65535
    ) {
      throw new RangeError("quantity out of Uint16 range");
    }

    // row.status already belongs to Status union guaranteed by decoder.
    statusCode[i] = STATUS_TO_CODE[row.status];
    quantity[i] = row.quantity;
  }

  return {
    itemIds: rows.map((row) => row.itemId),
    category,
    titles,
    statusCode,
    quantity
  };
}
```

**Inputs must be validated at the boundary.** `StockRow` is a TypeScript type annotation and does not validate JSON at runtime. The function still validates `quantity` before writing to typed arrays to prevent silent out-of-range wrapping; runtime decoders for `itemId`, `title`, `status`, and `category` are required for external input.

### 11.3. Reconstructing a Single Row

```ts
function stockRowAt(
  data: StockColumns,
  index: number
): StockRow {
  const n = rowCount(data);
  if (!Number.isSafeInteger(index) ||
      index < 0 || index >= n) {
    throw new RangeError("Invalid index");
  }

  return {
    itemId: data.itemIds[index],
    category: categoryAt(data.category, index),
    title: checkedTitleAt(data, index),
    status: decodeStatusCode(data.statusCode[index]),
    quantity: data.quantity[index]
  };
}
```

This relies on the invariant that **`title` is always a string, never null**. Rather than writing `textAt(...) ?? ""` and masking contract violations as empty strings, it calls `checkedTitleAt` to reject non-conforming null values. The helper is declared right below; function declarations in TypeScript/JavaScript are hoisted and callable before their textual appearance.

To enforce this cleanly:

```ts
function checkedTitleAt(
  data: StockColumns,
  index: number
): string {
  const value = textAt(data.titles, index);
  if (value === null) {
    throw new Error("title must not be null");
  }
  return value;
}
```

In production code, also validate all column metadata (lengths, offsets, UTF-8, null flags) upfront when loading external buffers; checking a single slot on demand does not replace whole-column integrity validation.

## 12. Filtering, Grouping, and Aggregating Without Decoding Strings Every Pass

A major benefit of categorical codes is numeric columnar processing.

### 12.1. Filtering by Status

```ts
function activePositions(
  data: StockColumns
): number[] {
  const n = rowCount(data);
  const result: number[] = [];

  for (let i = 0; i < n; i++) {
    if (data.statusCode[i] === STATUS_TO_CODE.active) {
      result.push(i);
    }
  }

  return result;
}
```

Each iteration compares a small integer without decoding `title` or `category`. The path reads only the `statusCode` column it needs.

### 12.2. Counting by Category Code

```ts
function countByCategory(
  packed: PackedCategories
): Map<string | null, number> {
  const counts = new Uint32Array(packed.dictionary.length);

  for (const code of packed.codes) {
    if (code >= counts.length) {
      throw new Error("Category code does not exist");
    }
    counts[code]++;
  }

  const result = new Map<string | null, number>();
  for (let code = 0; code < counts.length; code++) {
    if (counts[code] === 0) continue;

    const name =
      code === 0 ? null : packed.dictionary[code];
    if (name === undefined) {
      throw new Error("Invalid dictionary");
    }

    result.set(name, counts[code]);
  }

  return result;
}
```

The result includes a `null` key if uncategorized rows exist. If the app must distinguish `unknown` from `null`, add a dedicated code/bitmap or explicit status union rather than merging them silently.

### 12.3. Note on Skewed Distributions

One category might hold 80% of rows while others are rare. This affects:

- Compressibility under run-length or bit-packing schemes.
- Index bucket sizes.
- Gains from filtering before touching more expensive columns.
- Hot-key contention in parallel updates.

Benchmark both uniform and skewed distributions. A code-comparison loop can be blazing fast, yet if a query matches 90% of rows, output construction and text decoding may still dominate total runtime.

## 13. ID Lookup Indexes and Codebooks Are Two Different Structures

A system can use all four simultaneously:

```text
itemId → rowIndex
categoryText → categoryCode
categoryCode → categoryText
rowIndex → quantity/status/title
```

- **ID index** locates specific records.
- **Dictionary** compresses and interprets categorical values.
- **Numeric columns** support scans and computations.
- **Text pool** recovers variable-length strings.

### 13.1. Building an ID → Position Index

```ts
function buildIdPositions(
  ids: readonly string[]
): Map<string, number> {
  const result = new Map<string, number>();

  for (let i = 0; i < ids.length; i++) {
    const id = ids[i];

    if (id.length === 0 || result.has(id)) {
      throw new Error("Empty or duplicate ID: " + id);
    }

    result.set(id, i);
  }

  return result;
}
```

When looking up:

```ts
const positions = buildIdPositions(["I1", "I2", "I3"]);
const index = positions.get("I2");

if (index !== undefined) {
  console.log(index); // 1
}
```

`Map.get` returns `undefined` when missing. **Never write `if (index)`** because index `0` is valid.

### 13.2. Row Position Is Not a Durable ID

Deleting rows, sorting columns, compacting, or `swap-remove` changes record positions. Any ID-to-position Map must be updated accordingly.

In SoA, moving row `i` means moving **every column of that row**, not just `quantity`. An offset-based text pool cannot swap variable-length entries as easily as fixed numeric arrays; you may need an indirection slot table or batch-rebuilt text pools.

## 14. Dictionary Versioning and Code Stability

Dictionary encoding is **context-dependent**. A file of codes without its accompanying dictionary usually cannot recover meaning.

A simple storage schema might look like:

```json
{
  "formatVersion": 1,
  "dictionaryId": "categories-v1",
  "dictionary": [null, "food", "tools"],
  "codes": [1, 1, 2, 0]
}
```

This is a **logical illustration**, not an optimal bit-level layout. Binary formats can store dictionary bytes, offsets, codes, and checksums/schema metadata separately.

### 14.1. What Must Stay Compatible

- `formatVersion`: how bytes/offsets/codes are laid out.
- `dictionaryId` or content fingerprint: which codebook applies.
- Code range and reserved values.
- Label normalization rules.
- Semantics of `null`, unknown, and unsupported variants.
- Rules for merging or upgrading dictionaries.

Never assume `dictionaryId="categories-v1"` suffices if dictionary contents can mutate under the same ID. Use truly immutable versions or reliable content fingerprints.

### 14.2. Migrations Can Remap Codes

Suppose older vs. newer dictionaries:

```text
v1: 1 = food, 2 = tools
v2: 1 = tools, 2 = food, 3 = books
```

Reading v1 codes with v2's dictionary swaps the two categories. Safe migration:

1. Identify the source dictionary.
2. Decode or construct a remap table `v1Code → v2Code`.
3. Translate all codes through the verified mapping.
4. Verify total row counts, per-category counts, and out-of-range codes.
5. Write the new format alongside its matching dictionary/version.

For **fixed business codes** like status codes in Section 7, never reassign an old code to a new meaning. Add a new code and update version-aware decoders instead of reusing published codes.

## 15. Managing Null, Unknown, Empty, and Unsupported Values

A frequent bug uses code 0 for every abnormal case.

| Case | Meaning | Representation approach |
| --- | --- | --- |
| `category=null` per contract | Intentionally no category | Sentinel 0 or validity bitmap |
| `category=""` | Empty string | Reject or allow per contract, never silently treat as null |
| Valid category not yet in local dictionary | New value needing a code | Extend dictionary if policy allows |
| Category outside permitted domain | Contract violation | Decoder returns error |
| Code absent from dictionary | Corrupted buffer or version mismatch | Reject/reconcile; never substitute another value |
| Older version encounters new category | Unsupported value | Quarantine, keep opaque, or upgrade decoder |

If you must distinguish **missing** JSON fields from explicit `null`, handle that during parsing/validation before packing into columns. A nullable column does not inherently preserve "was the field absent vs. null"—unless extra metadata/bitmaps record it.

### 15.1. Watch Out for Zero-Initialized Defaults

`codes[i] = 0` is the default of a newly allocated typed array. If `0` means null and code forgets to populate a valid row, a bug quietly masquerades as "no category."

Ensure:

- Every index is written during packing.
- Processed element counts are verified.
- Column-wide invariants run in tests.
- Explicit initialization status/flags or dedicated sentinels are used where appropriate.
- Zero-initialization is never treated as proof of true nullity.

## 16. Lookup via Hash Map, Array, or Binary Search?

Depending on key shape and query pattern, several options fit:

| Structure | Query | Advantage | Trade-off |
| --- | --- | --- | --- |
| `Map<string, number>` | Label → code | Clear, flexible | Hash/object overhead, runtime-dependent |
| `Array<string>` | Contiguous code → label | Direct positional access | Codes must stay in bounds; guard reserved values |
| Sorted array + binary search | Find label in sorted dictionary | Minimal auxiliary structures, fits immutable data | `O(log K)` string comparisons and sorting cost |
| Trie / prefix index | Prefix search | Supports prefix queries | Higher memory/implementation complexity |
| Inverted index | Label → list of row IDs | Returns matching row groups fast | Must update on insert/update/delete |
| Bitmap / bitset | Filter by categorical values | Suits analytical workloads | Size/selectivity must be measured |

A 3-label dictionary needs no `Map` if codes are contractually fixed. With hundreds of thousands of dynamic labels, a Map helps build the dictionary, after which you can drop `codeByName` if only decoding is needed.

### 16.1. Dictionary Codes vs. Inverted Index

Dictionary:

```text
row 0 → categoryCode 1
row 1 → categoryCode 1
row 2 → categoryCode 2
```

Inverted index:

```text
categoryCode 1 → row IDs [0, 1]
categoryCode 2 → row IDs [2]
```

Dictionaries provide **compact column storage and code-level scans**. Inverted indexes provide **direct jumps to rows matching a code**. Both can coexist, though the index adds memory and update costs. If you routinely scan the whole column anyway, an inverted index does not always help.

## 17. Updating Text and Dictionaries

Not every layout suits in-place updates.

### 17.1. Changing Category

If a record switches from `"food"` to `"tools"` and both exist in the dictionary, you can simply update `codes[i]` (after contract checks). If the new label is absent:

- Append the label to the dictionary and allocate a new code.
- Batch changes and re-encode the batch.
- Keep a separate delta log and compact on a schedule.
- Reject if category is a closed set.

Ensure all secondary indexes and derived statistics update alongside.

### 17.2. Changing Title to a Different Byte Length

In a UTF-8 + offsets pool, changing a string's byte length can force shifting trailing bytes and updating many offsets. Hence contiguous columns fit **bulk reads** or **mostly immutable data** far better than per-edit string mutation.

Options to consider:

- Rebuild the affected chunk/batch.
- Append new text to an append-only region and maintain separate offset/length tables.
- Indirect through handles to non-contiguous byte regions.
- Keep mutable objects for live edits and periodically build columnar snapshots for scans.

Each brings different fragmentation, compaction, lookup, and sync costs. Choose by read/write ratio.

### 17.3. Ownership and Copies

A `Uint16Array` inside TypeScript `Readonly<...>` remains mutable at runtime. Sharing references across modules risks accidental corruption of validated data.

For an immutable snapshot:

- Do not expose writable buffers to read-only consumers.
- Return copies or read-only views/APIs.
- Define buffer ownership clearly when transferring across workers.
- With `SharedArrayBuffer`, design explicit synchronization and data-race safety.
- When swapping dictionaries, never let old codes read a new dictionary without remapping.

**Correctness does not come from naming something "readonly"; it comes from contracts and actual ownership.**

## 18. Compute and Memory Costs in Real Systems

A directional comparison:

| Aspect | Strings in objects | UTF-8 + offsets | Dictionary codes |
| --- | --- | --- | --- |
| Readability & debugging | High | Requires decoding | Requires dictionary lookup |
| Updating one string | Usually convenient | Can require byte shifting / compaction | Convenient if code already exists |
| Value repetition required | None | None | Pays off when values repeat heavily |
| Random string access | Direct | Read offsets and decode | Lookup code then label |
| Scanning/filtering by category | String comparison | Often requires slicing/decoding bytes | Integer comparison |
| Memory overhead | Runtime-dependent | Bytes + offsets + validity | Codes + labels + lookup |
| JSON API | Easy to serialize | Must decode | Must decode |
| Merging batches | Simple at schema level | Controlled buffer/offset concatenation | Must unify or remap dictionaries |
| SIMD | Strings are not typical numeric SIMD inputs | Depends on byte-processing algorithm | Contiguous codes can help |
| Update desync risks | Usually scoped inside object | Offsets and byte pool can drift | Codes and dictionary can drift |

### 18.1. Do Not Equate "Fewer Bytes" with "Faster"

Dictionary encoding shrinks the code column, yet a query displaying category names for 100% of rows still decodes every label. If you encode and decode on every request, conversion time can erase scan gains.

For selective filters returning a few percent of rows, filtering on codes first and decoding text only for matched rows usually wins. Measure CPU, memory, decode counts, GC, and latency.

### 18.2. Locality and Cache

SoA places category codes, status codes, or quantities in relatively contiguous numeric arrays. Reading one column accesses adjacent values more densely than scattered objects.

Still:

- Gains depend on data size, cache hierarchy, CPU, and runtime.
- Fetching many fields of one record can favor a record-grouped layout.
- Random dictionary lookups can trigger cache misses.
- Converting between layouts allocates extra memory.

**Access paths matter more than architectural labels**: know which columns your app reads, how often, and in what order.

### 18.3. SIMD and Categorical Codes

Numeric codes in typed arrays suit:

- Comparing one code against many elements.
- Counting per group.
- Building filter masks.
- Combining with numeric columns for aggregations.

Still, using typed arrays **does not prove** the JS engine emits SIMD instructions. Verify with profilers/tools and target-platform benchmarks. For a one-off scan of a few thousand rows, vectorization gains may be dwarfed by JSON parsing and allocations.

## 19. ECS and Systems Using Text / Categorical Codes

In Entity–Component–System (ECS), hot components like `Position` or `Velocity` hold numbers scanned continuously by systems. Text like `displayName` or categories like `faction` have different access patterns:

```text
EntityId → Position/Velocity (movement system)
EntityId → NameId → text pool (UI when rendered)
EntityId → FactionCode (filter by faction)
FactionCode → faction metadata (lookup table)
```

A collision system never needs to decode entity names each frame. A UI system decodes only visible entities. A squad system filters on integer `FactionCode`.

### 19.1. Not Every Component Should Use a Dictionary

If a game has 1,000 entities whose display names change often, plain strings are simpler. With millions of entities and dozens of states, numeric codes save memory and speed scans.

Key questions:

- Which data runs on the hot path?
- How many distinct values exist?
- How often is decoding needed?
- Are components moved/compacted frequently?
- Must codes remain stable across save/load or networking?

### 19.2. Codebooks Across Save Games or Network Messages

Local codes can change on restart. If a save file writes code 2 without dictionary/version metadata, the next run may not know what code 2 means.

Use stable IDs or store codebook metadata. Prevent in-memory layouts from accidentally becoming long-term file/network contracts.

## 20. Data Safety and Privacy

A tighter layout does not automatically make data safer.

### 20.1. Unicode and Confusable Names

Two visually similar strings can use different code points, such as Latin letters vs. homoglyphs from another script. Never treat "looks identical" as proof of identical identifiers.

For domains, emails, usernames, SKUs, or IDs, enforce Unicode rules, case folding, and confusable protections per domain standards. Never blindly normalize free-form prose, which can alter meaning or drop information.

### 20.2. Dictionaries and Sensitive Data

If labels are emails, account numbers, or PII, building a dictionary concentrates all distinct sensitive values into an easily readable list. Hashing labels **is not automatic anonymization**; low-entropy codes can be probed or reversed.

Apply access control, encryption at rest/in transit, log redaction, retention policies, and deletion workflows. When source data is deleted, scrub copies across dictionaries, indexes, caches, and snapshots per policy.

### 20.3. Malicious Payloads and Resource Exhaustion

An input with a million distinct categories rapidly inflates a dictionary. A multi-hundred-MB `title` causes huge allocations right at encoding.

Cap sizes before parsing, validate cardinality and field lengths, and bound total bytes. Never assume internal systems always send valid-domain payloads.

## 21. Testing Correctness: From Bytes to Meaning

An encoding must preserve exact data semantics within the contract. Test cases should cover:

| Group | Test case | Expected behavior |
| --- | --- | --- |
| UTF-8 | `"Cà phê"` | Round-trips accurately |
| UTF-8 | Emoji `"🚀"` | 2 UTF-16 code units, 4 UTF-8 bytes |
| Unicode normalization | Composed/decomposed | NFC policy applied consistently if required |
| Empty text | `""` | Distinct from null |
| Null text | `null` | Validity flag 0 |
| Corrupt bytes | Invalid UTF-8 | Strict decoder rejects |
| Offsets | Decreasing or past `bytes.length` | Reject buffer |
| Repeated category | Two `"food"` rows | Same code within same dictionary |
| Null category | `null` | Code 0 |
| Invalid category | Empty string forbidden by contract | Reject |
| High cardinality | Exceeding 65,535 values | No `Uint16` overflow/wrap |
| Different-order dictionaries | Code 1 has different meaning | Never compare codes directly |
| Bad code | Code past dictionary length | Reject |
| Unknown status | Status code 9 | Never silently map to active |
| Reordered rows | Columns sorted out of sync | Tests must catch mismatch |
| Title update | New text with different byte length | Offsets and byte pool stay consistent |
| Duplicate ID | Two rows sharing ID in unique index | Reject per contract |
| Aggregations | Category counts pre/post pack | Matching results |

### 21.1. Basic Test Example

```ts
const input = [
  "Cà phê",
  "",
  null,
  "🚀",
  "Trà xanh"
] as const;

const encodedText = packText(input);

for (let i = 0; i < input.length; i++) {
  if (textAt(encodedText, i) !== input[i]) {
    throw new Error("UTF-8 round-trip failed at " + i);
  }
}

const inputCategories: ItemForEncoding[] = [
  { itemId: "I1", category: "food" },
  { itemId: "I2", category: "tools" },
  { itemId: "I3", category: null },
  { itemId: "I4", category: "food" }
];

const encodedCategories = packCategories(inputCategories);

for (let i = 0; i < inputCategories.length; i++) {
  if (
    categoryAt(encodedCategories, i) !==
    inputCategories[i].category
  ) {
    throw new Error("Category round-trip failed at " + i);
  }
}
```

These tests check internal round-trips on valid Unicode strings. For external data, also test tampered buffers, truncated offsets, wrong dictionaries, and unsupported codes.

### 21.2. Property-Based Testing

Using seeded random inputs:

1. `decode(encode(values))` matches `values` under the published normalization policy.
2. Code 0 appears only on null rows (if that is the policy).
3. Every non-zero code maps to a label at `dictionary[code]`.
4. Sum of code frequencies equals `N`.
5. Row counts across all columns match.
6. Category counts on the object model equal counts on codes.
7. Merging two batches via remapping matches decoding both and merging.
8. Typed-array conversions leave in-domain values unchanged.

Boundary cases such as `N=0`, single-element arrays, 65,535 categories, empty strings, invalid surrogates, and malformed UTF-8 bytes need targeted tests; random generators rarely hit them.

## 22. Benchmarking and Choosing Layouts by Workload

A fair benchmark compares **identical output semantics** across representations:

- Objects with strings.
- UTF-8 + offsets.
- Dictionary codes with lookup tables.
- Hybrid columnar (category/status/quantity) plus text pool.

### 22.1. Representative Workloads

| Workload | Measurements to capture | What usually decides |
| --- | --- | --- |
| W1: filter `status=active` on 1M rows | Latency, rows/s, cache/GC | Code vs. string comparison |
| W2: group `category` and count | Throughput, peak memory | Cardinality, skew |
| W3: display 100 titles | Decode time and allocations | Random access, UTF-8 decoding |
| W4: update 10% of titles | Edit time, fragmentation, rebuild | Update suitability of layout |
| W5: ingest JSON into layout | Parse + validate + encode | Initial conversion cost |
| W6: serialize results to JSON | Decode + format | API compatibility |
| W7: merge two batches with distinct dictionaries | Remap time, memory | Codebooks and ID stability |
| W8: reload from file | Load, validate, rebuild index | Versioning and contract durability |

### 22.2. Metrics to Report

- p50/p95/p99 latency for key queries.
- Throughput in elements/sec or MB/sec.
- Peak memory and steady-state footprint.
- Object/allocation counts and GC time if measurable.
- Breakdown of parse/validate/pack/compute/decode times.
- Cardinality and label distribution.
- Read/write ratio and update latency.
- Dictionary or ID-index lookup counts.
- Reproducibility: runtime version, CPU, sample data, and seed.

### 22.3. Conversion Trade-Off Formula

If a pipeline pays to convert data into a new layout:

\[
T_{\mathrm{new}} = T_{\mathrm{encode}}
+ R \times T_{\mathrm{scan,new}}
+ T_{\mathrm{decode}}
\]

While keeping the old layout costs:

\[
T_{\mathrm{old}} = R \times T_{\mathrm{scan,old}}
\]

Where `R` is the number of scans, encoding pays off only when scan savings across `R` passes outweigh encode and decode costs. Measure rather than assuming SoA/dictionaries always win.

### 22.4. Do Not Confuse Memory Optimization with Latency Optimization

Dictionary encoding can cut footprint while adding object-reconstruction overhead for API responses. Direct strings can serve short display requests faster. Optimize for **measured system goals**, not one field's byte count.

## 23. Quick Decision Rules

When choosing a representation, ask in order:

1. **Field role:** display label, identifier, category, status, or free text?
2. **Contract:** required or nullable? Are external codes stable? Which Unicode rules apply?
3. **Distribution:** what are `N` and `K`? Heavy repetition? Hot keys?
4. **Access pattern:** columnar scan, ID lookup, text display, or content search?
5. **Lifecycle:** load once and read many times, or continuously mutated?
6. **Precision:** are numeric bounds, reserved codes, and null preserved?
7. **Compatibility:** are dictionaries versioned and remapped on batch merges?
8. **Ownership:** who may mutate buffers, and when do snapshots take effect?
9. **Conversion cost:** do encode/pack/decode swallow scan gains?
10. **Testability:** can you round-trip, rebuild, and reconcile against the logical model?

### 23.1. Selection Table

| Need | Suggested starting representation | What to verify |
| --- | --- | --- |
| Display names for a few thousand rows | Strings in objects | Clarity, acceptable cost |
| Free text across millions of rows | UTF-8 + offsets if compact columns needed | Decode, update, byte lengths |
| Three-value status | Small fixed contract-defined codes | Reserved values, versioning |
| Small-K, large-N category | Dictionary encoding | Cardinality, merge/remap, lookup |
| Fast SKU lookup | Map/index by ID or SKU | Uniqueness, normalization, write ownership |
| Multi-language category names | Stable categoryId + locale lookup | Never use display labels as IDs |
| Scanning millions of quantities | Typed array if domain fits | No truncation/overflow, pack cost |
| Frequently accessed ECS components | Columnar/archetype layout if workload fits | Access speed, entity churn |
| Highly dynamic titles updated constantly | Mutable objects or append+compact | Byte-pool update overhead |
| JSON API payloads | Meaningful external strings/IDs | Schema and compatibility |

## 24. Common Mistakes and Fixes

| Misconception | Consequence | Fix |
| --- | --- | --- |
| Treating one character as one byte | Wrong bounds and corrupt UTF-8 slicing | Distinguish UTF-16, code points, and UTF-8 bytes |
| Using `string.length` as wire size | Wrong byte estimates | Measure actual UTF-8 bytes |
| Normalizing IDs like display text | Can accidentally merge distinct IDs | Per-field normalization policies |
| Converting string SKUs to numbers | Loses leading zeros, breaks identity | Preserve codes per contract |
| Treating dictionary codes as durable IDs | Cross-batch merges corrupt meaning | Use stable IDs or remap |
| Using 0 for all error/edge states | Conflates null, unknown, unsupported | Reserve dedicated codes/bitmaps and explicit errors |
| Letting new categories overflow `Uint16` | Silent wrapping/truncation | Check cardinality before assigning |
| Saving codes without dictionary | Un-decodable files | Persist dictionary/version alongside codes |
| Changing dictionary without remapping codes | Silent category corruption | Tested migration |
| Assuming typed arrays are runtime-readonly | Other modules still mutate them | Ownership rules, copies/snapshots |
| Updating one column without updating others | Mixes data across entities | Atomic multi-column update APIs |
| Using a text pool for constantly edited strings | Heavy compaction/rebuild overhead | Match layout to update rate |
| Assuming dictionaries always save RAM | Runtimes share strings; lookup adds overhead | Measure actual memory |
| Skipping parse/encode in benchmarks | Skewed end-to-end estimates | Benchmark end-to-end |
| Equating SoA with SIMD | Unverified performance claims | Profile/benchmark on target runtime |
| Logging sensitive dictionaries verbatim | Leaks distinct sensitive values | Enforce access, redaction, and retention controls |

## 25. Practice Exercises

### Exercise 1 — Classify Field Roles

A table has `userId`, `displayName`, `countryCode`, `accountStatus`, and `bio`. Classify each as identifier, display label, closed-domain categorical, or free text. Propose a storage layout for 2 million rows mostly filtered by status/country.

### Exercise 2 — Bytes and Unicode

Predict `.length` in JavaScript and UTF-8 byte length for `"Cà phê"` and `"🚀"`. Why can't JS `.length` enforce an exact 10 KB payload cap?

### Exercise 3 — Dictionary Encoding

Given categories:

```text
["books", null, "tools", "books", "food", "tools"]
```

Reserve code 0 for null and assign 1, 2, ... in first-seen order. Write out `dictionary` and `codes`. If another dataset encounters `"tools"` before `"books"`, can codes be compared directly across the two datasets?

### Exercise 4 — Stable Codebook

Two services share a status column. Service A assigns `1=active, 2=paused`; Service B assigns `1=paused, 2=active`. Describe the failure when mixing data and propose API vs. in-memory representations.

### Exercise 5 — Null and Empty String

In a UTF-8 pool with offsets, `""` and `null` both span 0 bytes. What extra data is needed to decode accurately? If JSON "missing field" must also be distinguished from `null`, where should that difference be handled?

### Exercise 6 — Buffer Validation

Write a validator for `PackedText`: offsets length `N+1`, starting at 0, non-decreasing, ending at `bytes.length`, valid flags strictly `0`/`1`. Explain when strict UTF-8 validation is needed.

### Exercise 7 — Aggregate by Category

From `PackedCategories`, write a function counting occurrences per code and mapping results to labels. What if a code exceeds dictionary length? Should you throw an error or assign a default category?

### Exercise 8 — Columnar Updates

One million titles sit in a text pool. Every second, 10% change length. Analyze why mutating one contiguous buffer in place is expensive; propose an alternative layout and benchmark plan.

### Exercise 9 — Data-Driven Layout Choice

Given 1 million rows, 50 distinct categories, and 900,000 distinct titles. Compare dictionary encoding for category vs. title. Account for code footprint, dictionary, lookup maps, encode/decode costs, and updates.

### Exercise 10 — ECS and Categorical Codes

A simulation has 500,000 entities with Position, Velocity, Faction, and DisplayName. Movement runs every frame; UI renders only 2,000 entities. Suggest layouts and when to decode DisplayName. What must be measured before pursuing SIMD?

### Exercise 11 — Dictionary Migration

File v1 stores `dictionary=[null,"food","tools"]` with `codes=[1,2,1]`. File v2 stores `dictionary=[null,"tools","food","books"]`. Write the v1-to-v2 remap table and resulting codes. Name the invariants to test.

<details>
<summary>Suggested Answers</summary>

**Exercise 1.** `userId` is a stable identifier; `displayName` is a display label; `countryCode` and `accountStatus` are categorical; `bio` is free text. Keep IDs explicit, encode status/country with contract codes, use a text pool only if justified, and benchmark the workload.

**Exercise 2.** `"Cà phê".length=6` yet 8 UTF-8 bytes; `"🚀".length=2` yet 4 UTF-8 bytes. `.length` counts UTF-16 code units, not network bytes.

**Exercise 3.** `dictionary=[null,"books","tools","food"]`; `codes=[1,0,2,1,3,2]`. Two differently assigned dictionaries cannot compare codes directly; decode or remap first.

**Exercise 4.** Identical codes carry opposite meanings, corrupting filters/groups/display. Use stable versioned API codes, and remap local in-memory dictionaries when needed.

**Exercise 5.** Use a validity bitmap/byte or dedicated sentinel to distinguish empty strings from null. Missing JSON fields should be handled during parse/validation before converting to the domain model.

**Exercise 6.** Check lengths, `offsets[0]=0`, non-decreasing offsets within byte bounds, last offset equals byte length, valid flags only 0/1. When reading external UTF-8 bytes, use a strict decoder to catch malformed bytes.

**Exercise 7.** Loop over `codes`, increment counts, and resolve labels via dictionary. Out-of-range codes indicate data corruption or version mismatch—reject rather than silently substituting a default.

**Exercise 8.** Longer or shorter titles shift trailing bytes and invalidate offsets. Consider append-only + indirection, small rebuildable chunks, or mutable objects compacted periodically. Measure update latency, fragmentation, memory, compaction, and read speed.

**Exercise 9.** Category has `K=50 \ll N`, fitting dictionary encoding well; title has `K=900,000`, so storing nearly every string plus codes requires measurement to justify. Factor in real JS memory and conversion overhead.

**Exercise 10.** Position/Velocity in numeric arrays or archetypes suited for hot systems; Faction as codes; DisplayName in a pool decoded only for visible UI entities. Measure scan speed, memory, random lookup cost, updates, and verify actual SIMD behavior.

**Exercise 11.** Remap `0→0, 1→2, 2→1`; `codes=[2,1,2]`. Verify total element count is unchanged and every decoded row keeps its original category.

</details>

## 26. Pre-Release Checklist

- [ ] Distinguished display labels, identifiers, categories, and local codes.
- [ ] Defined Unicode normalization contracts per field type.
- [ ] Bounded bytes, field lengths, cardinality, and element counts before large allocations.
- [ ] Separated null, empty string, missing, and unsupported values.
- [ ] Chosen code widths covering domain range and reserved values.
- [ ] Stored/transmitted dictionary alongside codes where long-term decoding is needed.
- [ ] Enforced immutable dictionary versions or IDs whose meanings never drift.
- [ ] Defined remapping rules when merging multi-batch data.
- [ ] Validated UTF-8 offsets as monotonic and in-bounds, with strict decoding where needed.
- [ ] Kept all columns aligned in row count across sorts, deletes, and compactions.
- [ ] Clarified ownership of typed arrays and mutable regions.
- [ ] Added round-trip tests and malformed-buffer tests.
- [ ] Measured encode, decode, query, update, GC, and peak memory costs.
- [ ] Avoided assuming SoA/typed arrays automatically yield SIMD.
- [ ] Verified sensitive data does not leak through dictionaries, indexes, or logs.

## 27. Glossary and Conclusion

- **Text:** string content that can be long, Unicode-rich, and meant for display.
- **Identifier:** value uniquely identifying an entity within a scope/contract.
- **Categorical value:** value from a distinct set of labels or states.
- **Codebook / dictionary:** table mapping codes to labels or vice versa.
- **Dictionary encoding:** storing compact codes for repeated values alongside a decoding dictionary.
- **Local code:** code meaningful within a single dictionary/batch, not inherently stable.
- **Stable domain ID:** durable business identifier with versioning rules and unchanging meaning.
- **UTF-8:** variable-length byte encoding for Unicode.
- **UTF-16 code unit:** the unit counted by `string.length` in JavaScript.
- **Code point / grapheme cluster:** Unicode scalar/code point vs. user-perceived character cluster.
- **Normalization:** canonicalization rule such as NFC or category trimming/casing.
- **Offsets + values:** variable-length storage using a byte buffer plus start/end offsets.
- **Validity bitmap:** flags marking each slot as present vs. null.
- **Cardinality:** count of distinct values in a column.
- **Lookup table:** structure mapping keys or codes to associated entries.
- **Inverted index:** mapping from a value to the list of row positions or IDs holding it.
- **SoA / AoS:** columnar layout vs. per-record grouped layout.
- **Locality:** memory proximity of accessed data and cache efficiency.
- **ECS:** Entity–Component–System architecture organizing component data and processing systems.
- **SIMD:** single instruction operating on multiple elements; verify on target runtime.
- **Ownership:** rules governing who may mutate, share, and free data.

**Conclusion:** Representing text, categorical codes, and lookup tables is about separating **data semantics** from **in-memory layout**. Inline strings maximize clarity; UTF-8 plus offsets handles variable-length text; dictionary encoding reduces repetition costs and enables code-level scans. Every optimization must preserve identifiers, valid domains, nulls, versions, and decodability. Following Data Oriented Programming, pick layouts based on actual access patterns and measure the whole pipeline before trading maintainability for footprint or speed.
