# String Hashing, Composite Keys, and Hash Function Computation Cost

Hash tables are commonly introduced with **expected O(1)** lookup, insertion, and deletion complexity. Yet if a key is a string millions of characters long, can a computer locate its slot **without reading the string's contents**? If a key comprises multiple fields such as `(course_id, language, version)`, where is the cost of building and hashing that composite key accounted for? And if two different keys yield the same hash value, is the table still correct?

These three questions point to one core insight: **expected O(1) for the hash-table structure usually assumes key hashing and key comparison costs are constant or accounted for separately**. On string keys and composite keys, those costs can depend on key size. Good design requires understanding the **hash/equality contract**, **key construction rules**, **key immutability**, and **distinguishing hash values from unique identifiers**.

This lesson belongs to the **Hash Tables** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**; emphasizing invariants, operations, and time/memory complexity to pick suitable structures. Here we focus on **string hashing, multi-field keys, and the actual cost of computing hashes**. Examples primarily use Python `dict` and `set`, while explaining principles that apply broadly to hash maps and hash sets.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the relationship among **key**, **hash value**, **table position**, **equality comparison**, and **collisions**.
2. Distinguish the cost of **hashing a fresh string** in string length from the cost of **finding the slot/bucket** once the hash is known.
3. Analyze composite keys such as `(course_id, locale, version)`: component count, per-component hashing cost, and hashability.
4. State two key rules: if `a == b` then `hash(a) == hash(b)`; attributes used for hash/equality **must not mutate** while a key sits in the table.
5. Use `tuple`, `dataclass(frozen=True)`, and string normalization to build keys with clear semantics.
6. Recognize issues with **concatenating fields without boundary encoding**, **Unicode**, **hash collisions**, **per-process randomized hashes**, and **mutable keys**.
7. Compare hash map costs against linear scans, search trees, and secondary indices by query workload.
8. Apply these ideas to caching, data grouping, frequency counting, and multi-dimensional algorithm state.

## 2. Recap of the hash table model

### 2.1. From key to storage location

A mapping like:

~~~python
scores = {
    "An": 8,
    "Bình": 9,
    "Chi": 10,
}

assert scores["Bình"] == 9
assert "Chi" in scores
~~~

provides **key-based lookup**. Conceptually, a hash table performs:

1. Compute the hash value `h = hash(key)`.
2. From `h` and table state, determine the location/sequence of locations to inspect.
3. If the location already holds another key with the same hash or mapped to the same region, use **key comparison** to tell them apart.
4. Return the value associated with the equal key, or conclude the key is absent.

~~~text
                     hash(key)
key "Bình" -------------------------------> h
                                            |
                                            v
                                     Table indexing
                                     +-------------+
                                     | slot / probe|
                                     +-------------+
                                            |
                                            v
                                      key? "Bình"
                                      value? 9
~~~

This is a **conceptual model**, not an exact specification of Python `dict`'s slot-selection algorithm. An implementation may use **chaining** (each bucket holds multiple elements), **open addressing** (probing slots along a sequence), or other variants. Never naively assume Python always places keys at `hash(key) % capacity`.

### 2.2. Two distinct cost layers

The work of looking up a key splits into:

\[
T_{\text{lookup}} =
T_{\text{hash}} +
T_{\text{probe}} +
T_{\text{equality}}.
\]

- `T_hash`: reading/processing the key to produce a hash value.
- `T_probe`: locating candidate slots from the hash, depending on table, load factor, and hash distribution.
- `T_equality`: checking whether candidate keys actually equal the target key.

In introductory analysis, `T_probe = O(1)` **expected** with good hash distribution and controlled load factor, while `T_hash` and a single comparison are **often assumed O(1)**. For a string key m characters long, that assumption must be unpacked: computing an uncached hash can be **O(m)**.

### 2.3. Hash and equality correctness invariants

The most important rule:

\[
a = b \;\Longrightarrow\; h(a) = h(b).
\]

In Python terms: **if `a == b` then `hash(a) == hash(b)` is mandatory** for objects permitted as hash keys.

The converse **does not hold**:

\[
h(a) = h(b) \;\not\Longrightarrow\; a = b.
\]

Two different keys can share a hash. A hash table must still use key comparison to store and retrieve them accurately.

In addition, the hash value and equality semantics of **a stored key** must stay stable for as long as the key resides in the table. Mutating hash/equality-contributing attributes after insertion can prevent the table from retrieving that key, even when holding a reference to the exact same object.

## 3. Why does hashing a string usually cost O(m)?

### 3.1. String contents must be examined

Suppose two strings are nearly identical:

~~~text
key_1 = "course:DS-100:lesson:000000001"
key_2 = "course:DS-100:lesson:000000002"
                                  ^ differs at end
~~~

A hash function tasked with distinguishing data based on content usually has to **process the string's units** so its output depends on the entire content. If a string has length m code units or m bytes in the hashed representation and has no pre-stored hash:

\[
T_{\text{hash-string}}(m)=O(m).
\]

In a model computing a fresh hash while reading the entire string, cost is typically **Θ(m)**. You cannot deduce "hashing a long string is always O(1)" just because the final hash fits into a fixed-width integer.

**The unit m must be specified clearly:** some algorithms hash UTF-8 bytes, while some runtimes hash internal Unicode representations. A string of 100 visible characters need not be 100 bytes; accented letters and emoji widen the difference.

### 3.2. An easily observed string hash model

The function below illustrates **the idea of reading character by character**, not for production hashing and with **no security guarantees**:

~~~python
def toy_string_hash(text):
    modulus = 1_000_000_007
    h = 0

    for ch in text:
        h = (h * 131 + ord(ch)) % modulus

    return h


assert toy_string_hash("ABC") == toy_string_hash("ABC")
assert toy_string_hash("") == 0
~~~

Each iteration processes one character, so for a string of length m, this function runs m iterations: **O(m)** time and O(1) auxiliary space under a fixed-width integer model.

Notes:

- Do not claim that two distinct strings **always** yield distinct hashes.
- Do not use this example's `h % modulus` to guess placement rules of Python's `dict`.
- Hand-rolled functions easily suffer deliberate collisions or weak distribution; do not replace a runtime's default hash with a "simple, readable" function without verified technical justification.
- In Python, arbitrary-precision integer arithmetic is not O(1) in general for huge integers, yet here `h` is bounded by a fixed modulus, so constant-time arithmetic is an appropriate model.

### 3.3. Looking up a long string can be slow even in a nearly empty table

Suppose a hash map contains just 10 keys, yet each key is a string one million characters long. If a hash must be computed **from scratch** for a fresh lookup string of that length, `T_hash` alone reads huge data. Having very few entries keeps `T_probe` small; it **does not remove** key-reading cost.

By contrast, if keys are machine-word integer `id`s with constant-cost hashing, lookup cost is much better approximated by the hash map's expected O(1) model.

Complexity statements should therefore mention **key characteristics**:

- Machine integer or small fixed key: hashing and comparison are usually O(1).
- Fresh string of length m: hashing is usually O(m).
- Very long string with **cached hash** per runtime mechanics: repeat lookups can be faster.
- Multi-field composite key: cost depends on field count and per-field hashing costs.

## 4. Cached hash: an important implementation detail

### 4.1. Python `str` and conditional optimizations

In standard **CPython** implementations, a `str` object caches its computed hash so subsequent `hash(s)` calls on **that exact same string object** avoid rescanning all contents. This is an implementation optimization, **not a license to analyze every string hash in every Python runtime as O(1)**.

~~~python
course = "COMPUTER_SCIENCE_DATA_STRUCTURES"

first = hash(course)
second = hash(course)

assert first == second
~~~

Both calls return the same value within the same process when the object is unchanged. This **neither proves** single-call speed **nor guarantees** the numeric hash stays stable across two separate process runs.

If two variables reference the exact same `str` object, cached hashing can help. If a program repeatedly **constructs fresh string objects from external inputs**, each new object may still pay full hash computation despite matching content. Do not rely on interning or invisible optimizations to guarantee application performance.

### 4.2. Tuple hashing must not be confused with `str` hash caching

A composite `tuple` key may contain strings whose hashes are already cached. In **standard CPython**, `hash(tuple_key)` still processes the tuple's elements on every call; tuples themselves **do not** share the same built-in hash caching as `str`.

~~~python
course_id = "DS-101"
locale = "vi"
key = (course_id, locale, 3)

assert hash(key) == hash(key)
~~~

The example asserts only value consistency, **not equal runtime cost** across the two calls. If component strings already have cached hashes, retrieving each string's hash may be faster, yet the tuple still must combine k element hashes. As field count k grows, **O(k)** combining work still matters.

### 4.3. Do not store `hash()` as a long-term identifier

In Python, hashes of `str` and `bytes` are commonly **randomized per process** to reduce susceptibility to deliberate collision attacks. The output of `hash("DS-101")` **must not be stored in a database**, sent to another system, or used as a stable identifier across runs.

If a **stable** data identifier is needed, use:

- An explicitly issued and managed business ID.
- Canonical serialization followed by a stable hash specifying algorithm, format, and version.
- A cryptographic hash such as SHA-256 when strong collision resistance is needed for content addressing or verification.

Both SHA-256 and full-content hashes must read their input: **O(m) in message length**. Picking a cryptographic hash does not automatically make lookups on long keys O(1). Nor does a stable hash **mean** keys are guaranteed unique: applications still need verification and collision-handling policies.

## 5. Collisions: equal hash does not mean equal key

### 5.1. The table still distinguishes distinct keys

Suppose `hash("An")` and `hash("Chi")` happen to match; that is **allowed**. Because a hash table must verify key equality, both entries can coexist independently.

Example creating deliberately colliding keys to observe correctness:

~~~python
class CollidingKey:
    def __init__(self, label):
        self.label = label

    def __hash__(self):
        return 7  # All objects of this type intentionally share a hash.

    def __eq__(self, other):
        return (
            isinstance(other, CollidingKey)
            and self.label == other.label
        )


table = {
    CollidingKey("A"): 10,
    CollidingKey("B"): 20,
    CollidingKey("C"): 30,
}

assert len(table) == 3
assert table[CollidingKey("B")] == 20
assert CollidingKey("D") not in table
~~~

The table remains correct because `A`, `B`, `C` are **not equal** under `__eq__`. Yet every key hashes to 7, so the number of candidates that must be compared can grow with element count.

### 5.2. Complexity under poor distribution

Let N be the number of stored keys:

- With a well-dispersed hash, controlled load factor, and cheap hash/equality, lookups are typically **O(1) expected**.
- When all keys collide, lookup or insertion can compare **O(N)** keys in the worst case, depending on collision handling.
- If each key comparison costs O(m) (such as comparing two very similar strings of length m), collision cost can reach **O(Nm)** plus hashing work.

A helpful expression is:

\[
T_{\text{lookup}}=O(C_h + P\cdot C_e),
\]

where `C_h` is hash computation cost, `P` is candidate count inspected, and `C_e` is the comparison bound per candidate. This is an estimate in a simple model; memory, allocations, or probing steps in specific implementations can add separate costs.

**Do not confuse collisions with correctness bugs**: collisions are normal and must be handled. The concern is **distribution and comparison counts**, especially with externally controlled inputs.

## 6. String equality can also take time

Two strings are equal when corresponding content matches per string rules; to compare two long strings differing near the end, a program may inspect many units:

~~~text
"aaaaaaaa...aaaaX"
"aaaaaaaa...aaaaY"
                 ^ differs at end
~~~

In a flat content-comparison model of m units, **worst-case comparison is O(m)**. Many implementations include fast paths that return early when two references point to the same object, when lengths differ, or when cached hashes already prove mismatch. Thus **not every `==` on strings executes m character comparisons**.

Yet when many keys share a hash and are nearly identical, `T_equality` can be substantial. This explains why:

- A **good hash** reduces not only slots probed, but also expensive key comparisons.
- Equal hashes **must never** replace the equality check.
- Performance studies of hash maps with long strings must jointly evaluate **hash cost, hash distribution, and equality cost**.

## 7. Composite keys: one key built from multiple fields

### 7.1. Practical problem

A learning platform may identify a lesson by:

- `course_id`: course code.
- `locale`: language, such as `"vi"` or `"en"`.
- `revision`: content revision number.

No single field **necessarily identifies** a lesson uniquely. Together, the triple forms a logical key:

~~~text
("DS-101", "vi", 3) -> Vietnamese content, revision 3
("DS-101", "en", 3) -> English content, revision 3
("DS-101", "vi", 4) -> Vietnamese content, revision 4
~~~

In Python, a tuple can be used:

~~~python
lessons = {}

key_vi_v3 = ("DS-101", "vi", 3)
key_en_v3 = ("DS-101", "en", 3)
key_vi_v4 = ("DS-101", "vi", 4)

lessons[key_vi_v3] = "Data Structures — revision 3 (VI)"
lessons[key_en_v3] = "Data Structures — revision 3 (EN)"
lessons[key_vi_v4] = "Data Structures — revision 4 (VI)"

assert lessons[("DS-101", "vi", 3)] == "Data Structures — revision 3 (VI)"
assert len(lessons) == 3
~~~

**Field order and data-type semantics** must be defined consistently across inserts and lookups. `("DS-101","vi",3)` differs from `("vi","DS-101",3)` under tuple equality.

### 7.2. Why not concatenate strings arbitrarily?

An error-prone implementation:

~~~python
def bad_key(left, right):
    return left + right


assert bad_key("ab", "c") == bad_key("a", "bc") == "abc"
~~~

Two distinct field pairs **collapsed into the exact same key string**. That is a **pre-hash key-encoding bug**, not a "hash collision" where distinct keys happen to share a hash. Once concatenated into the same string, the table **cannot tell** the two original pairs apart.

Even with a delimiter, if data itself can contain the delimiter, ambiguity remains:

~~~python
def with_separator(left, right):
    return left + ":" + right


assert with_separator("a:", "b") == with_separator("a", ":b")
~~~

The safe, readable Python approach is a tuple of individual components:

~~~python
assert ("ab", "c") != ("a", "bc")
assert ("a:", "b") != ("a", ":b")
~~~

If keys **must** be serialized to strings/bytes for cross-system exchange, use an **unambiguous** encoding rule: e.g., per-field length prefixes, proper escaping, canonical framing, or structured serialization with type tags. Never pick a delimiter character and merely hope inputs never contain it.

### 7.3. Composite keys need immutability and schema consistency

If a system uses `(course_id, locale, revision)`, and one place writes revision as `"3"` (string) while another writes `3` (integer), the two tuples are **not equal**:

~~~python
assert ("DS-101", "vi", "3") != ("DS-101", "vi", 3)
~~~

So agree uniformly on:

- Exact field **order**.
- Exact data **types** (string code, integer revision, timestamp...).
- Normalization rules for case, Unicode, and whitespace.
- Identification scope: does the key need tenant ID, entity kind, or namespace?
- Whether `None` (missing) differs from empty string or a default value?

A hash function cannot fix an **inconsistent key schema**. Two logically identical keys built inconsistently become two separate entries.

## 8. What does hashing a tuple cost?

### 8.1. Sum of component costs

Suppose a tuple has k components:

\[
K=(x_1,x_2,\ldots,x_k).
\]

A typical cost model for hashing a tuple is:

\[
T_{\text{hash-tuple}}=O\left(k+\sum_{i=1}^{k} C_{\text{hash}}(x_i)\right),
\]

where `C_hash(x_i)` is the cost to retrieve/compute the i-th component's hash.

Interpretation:

- The algorithm must combine hashes of **k components**: at least O(k) work directly.
- If a component is a small machine integer, its hash cost is usually O(1).
- If a component is a fresh string of length `m_i`, hashing from scratch can cost O(`m_i`).
- If a string's hash is already cached per implementation, the string's cost may drop, while combining k components still remains.
- If a component is a **nested tuple**, hashing cost can recurse into the nested structure's components.

For example, `("DS-101", "vi", 3)` has k=3, so in most applications with small fixed sizes, cost is modest. Yet a tuple holding **tens of thousands of elements** does not automatically have O(1) hashing.

### 8.2. Tuple construction cost and hashing cost are distinct

~~~python
course_id = "DS-101"
locale = "vi"
revision = 3

key = (course_id, locale, revision)
value = lessons.get(key)
~~~

There are at least two pieces of work:

1. **Building the key** from components, e.g., creating a k-element tuple: O(k) in the general model.
2. **Hashing and probing** on that key: O(k) plus component hashes, then probe and equality costs.

With fixed k=3, both are commonly rolled into O(1) in table entry count. Yet if k scales with input size, k cannot be dropped from analysis.

Also distinguish a tuple referencing **existing strings** from **creating fresh strings** per component. Parsing JSON, normalizing text, or decoding payloads to build keys lies outside `dict` lookup itself yet remains part of total application cost.

### 8.3. Nested keys and equality cost

~~~python
key_a = (("DS-101", "vi"), (1, 2, 3))
key_b = (("DS-101", "vi"), (1, 2, 3))

assert key_a == key_b
assert hash(key_a) == hash(key_b)
~~~

Hashing nested tuples processes participating subcomponents, not a single constant hash just because `key_a` is one variable name. Equality compares components in order and descends into nested structures until finding a difference; worst-case cost depends on total size of compared parts.

## 9. Hashability: the requirement to serve as a key

### 9.1. Outer-shell immutability is not enough

Python `dict` and `set` require **hashable** keys/elements. A tuple is immutable in slot count/positions yet **not hashable** if it contains an unhashable component such as `list`:

~~~python
good_key = ("DS-101", "vi", 3)
assert isinstance(hash(good_key), int)

bad_key = ("DS-101", ["vi", "en"])

try:
    hash(bad_key)
except TypeError:
    pass
else:
    raise AssertionError("Tuple containing a list must not be hashable")
~~~

Saying "tuples are always valid keys" is false. **Every component** must be checked.

### 9.2. Why are mutable `list`/`dict`/`set` usually unhashable?

Standard lists, dictionaries, and sets can mutate their contents. If an object were used as a key and then mutated in a way changing its hash/equality, its storage location in the table would become invalid.

~~~python
# Invalid:
# lookup = {[1, 2]: "value"}  # TypeError: unhashable type: 'list'

lookup = {
    (1, 2): "value",          # Tuple of ints: valid.
}

assert lookup[(1, 2)] == "value"
~~~

To represent a set of IDs inside a key, Python offers `frozenset` (immutable set, hashable if all elements are hashable):

~~~python
access = {
    frozenset({"read", "write"}): "editor",
    frozenset({"read"}): "viewer",
}

assert access[frozenset({"write", "read"})] == "editor"
~~~

Here **order does not matter** because set/frozenset is used; unlike tuples, where `("read","write")` differs from `("write","read")`. Choose a representation matching **key semantics**, not merely hashability.

### 9.3. Hash/equality stability matters more than syntactic form

Some objects are **mutable** yet hashable by *identity* with a stable hash; others look immutable yet hold references to mutable data. The rule to protect is that **every attribute affecting key equality and hash does not change** while the key resides in the map.

Flawed design example:

~~~python
class MutableKey:
    def __init__(self, code):
        self.code = code

    def __hash__(self):
        return hash(self.code)

    def __eq__(self, other):
        return (
            isinstance(other, MutableKey)
            and self.code == other.code
        )


key = MutableKey("DS-101")
table = {key: "lesson"}

# DANGER: mutating an attribute used by __hash__/__eq__.
key.code = "DS-102"

# There is no guarantee that table[key] or lookup via an equivalent key
# still works properly after this violation. Do not do this in applications.
~~~

With a changed hash, the key may sit in a probe region corresponding to the old hash, so lookups with the new hash miss it. Do not try fixing it by "re-calling hash"; **never mutate stored keys**, or safely delete the old entry and insert a new one while old state is intact.

## 10. Named-field composite keys via dataclasses

Tuples are concise yet make it easy to swap field order when multiple fields share the same type. An **immutable dataclass** expresses a composite key with explicit field names:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LessonKey:
    course_id: str
    locale: str
    revision: int


cache = {}

key = LessonKey(
    course_id="DS-101",
    locale="vi",
    revision=3,
)
cache[key] = "Lesson content"

same_key = LessonKey("DS-101", "vi", 3)

assert same_key == key
assert hash(same_key) == hash(key)
assert cache[same_key] == "Lesson content"
~~~

With hashable fields, `@dataclass(frozen=True)` generates field-based equality and hash by default when not overridden abnormally. This makes the key schema clear. It **does not** prove an object's hash call is always O(1): hashing still examines its fields.

### 10.1. `frozen` does not mean deep immutability

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class BadLessonKey:
    course_id: str
    tags: list[str]


bad = BadLessonKey("DS-101", ["intro"])

try:
    hash(bad)
except TypeError:
    pass
else:
    raise AssertionError("List inside key is unhashable")
~~~

`frozen=True` blocks **direct field reassignment** via dataclass mechanics, yet does not freeze a nested `list`. To hold a fixed sequence of tags in a key, pick a tuple:

~~~python
@dataclass(frozen=True, slots=True)
class TaggedKey:
    course_id: str
    tags: tuple[str, ...]


tagged = TaggedKey("DS-101", ("intro", "core"))
assert isinstance(hash(tagged), int)
~~~

For an **order-independent** set of tags, `frozenset[str]` can fit better than tuple. Note that using `frozenset` also **deduplicates tags** per set semantics.

### 10.2. Caution when writing `__eq__` and `__hash__` manually

If two keys are considered equal under a normalization rule, `__hash__` must use the **same rule**. For instance, if `__eq__` ignores case while `__hash__` hashes raw case-sensitive strings, two equal objects can yield different hashes, violating the contract.

A simpler practice is **normalizing data before creating the key**, so tuple/dataclass equality and hash naturally stay consistent.

## 11. Unicode, letter case, and string key normalization

### 11.1. Two visually identical strings may not compare equal

Unicode allows certain characters to be represented as a **precomposed code point** or as a **base letter plus combining mark**:

~~~python
composed = "\u00e9"       # é: single code point.
decomposed = "e\u0301"   # e + combining acute accent.

assert composed != decomposed
~~~

Two strings can look identical, yet Python's default `==` compares code-point sequences and returns `False`. This is **not a hash bug**. Dictionaries obey the defined equality relation; if an application wants both strings treated as the same key, it must **normalize deliberately**.

### 11.2. NFC normalization

~~~python
import unicodedata


def canonical_text(text):
    return unicodedata.normalize("NFC", text)


a = canonical_text("\u00e9")
b = canonical_text("e\u0301")

assert a == b
assert hash(a) == hash(b)

lookup = {a: "letter e with acute"}
assert lookup[b] == "letter e with acute"
~~~

For systems storing user-entered IDs, decide explicitly whether to normalize Unicode. If an ID is an **exact byte token**, normalizing or casefolding automatically could wrongly merge distinct codes. Normalization rules are **business rules**, not hash-optimization tricks.

### 11.3. Casefolding for case-insensitive keys

~~~python
def canonical_casefold(text):
    return unicodedata.normalize(
        "NFC",
        unicodedata.normalize("NFC", text).casefold(),
    )


assert canonical_casefold("Straße") == canonical_casefold("STRASSE")

titles = {
    canonical_casefold("Data Structures"): "course-1",
}

assert titles[canonical_casefold("data structures")] == "course-1"
~~~

`casefold()` handles Unicode case-insensitive comparison more broadly than `lower()` in many cases. Still, normalization and casefolding **do not** resolve all natural-language rules, whitespace, visually confusable characters (homoglyphs), locale-dependent IDs, or anti-spoofing requirements. User-facing or security-sensitive systems must specify valid ID policies precisely.

### 11.4. Normalization cost is also key-construction cost

If a query runs:

~~~python
key = (
    canonical_casefold(raw_course_id),
    canonical_casefold(raw_locale),
)
value = mapping.get(key)
~~~

then total cost includes **scanning and building normalized strings**, **creating the tuple**, **hashing the tuple/components**, and **probing the map**. String normalization can scale with input and output length; even with only a few entries in the map, the entire pipeline cannot be collapsed to O(1).

If normalized IDs are reused repeatedly, normalize **once at the input boundary** and reuse the validated representation. Note that caching normalized results consumes extra memory and needs an eviction policy if IDs grow unboundedly.

## 12. Hashes guarantee neither uniqueness nor cryptographic strength

### 12.1. Collisions are inevitable on large domains

The set of strings is theoretically infinite, whereas a hash function outputs into a finite value set (such as machine-word size). By the pigeonhole principle, **two distinct inputs must share a hash** whenever inputs outnumber possible hashes.

Therefore:

- Never use `hash(x) == hash(y)` as proof that `x == y`.
- Never treat a hash value as an **absolute unique ID** for a record.
- Hash tables preserve correctness by pairing hashing with **equality**, or an equivalent key-verification mechanism.

### 12.2. Hash-table hashes and cryptographic hashes serve different goals

| Concept | Hash used for dict/set | Cryptographic hash like SHA-256 |
|---|---|---|
| Primary goal | Spread keys for efficient lookup | Produce digest with strong collision/preimage resistance by design |
| Used to tell two keys apart in a table? | Yes, yet equality must be checked when needed | Matching digests still are not mathematical proof of absolute uniqueness |
| Stable across processes? | Do not rely on Python `hash()` for strings | Deterministic given algorithm and exact input |
| Cost on data of length m | Usually O(m) if computed from scratch | O(m) to read/process entire message |
| Suitable as long-term stored ID? | Do not use `hash()` values as IDs | Usable in content-addressed ID designs, with verification and risk management |

Example producing a stable digest from UTF-8:

~~~python
import hashlib


def content_digest(text):
    data = text.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


assert content_digest("abc") == content_digest("abc")
assert content_digest("abc") != content_digest("abd")
~~~

The example shows two specific inputs produce distinct digests, **not** a claim that all distinct strings have distinct SHA-256 digests. When computing identifiers from multiple fields, serialize **unambiguously** and fix Unicode/encoding/version conventions before hashing; otherwise key-concatenation bugs persist even with a strong cryptographic hash.

### 12.3. Hash-collision DoS and untrusted inputs

When users control key count and content, a weak hash can be abused to trigger heavy collisions, slowing operations sharply. Many runtimes use randomization or collision-mitigation techniques as partial protection, yet do not treat them as proof of total immunity.

Beyond hashing, applications still need bounds on **key length**, **key count**, **payload size**, and processing resources. Even a single gigantic string can burn CPU to parse/normalize/hash without any table collisions.

## 13. Full complexity: n, m, k, and L

To avoid reusing the same letter n for two quantities, write:

- `N`: number of entries stored in the hash table.
- `m`: length of a string key being processed (in the hash function's units).
- `k`: number of fields in a composite key.
- `L`: total size of component data hashed from scratch; e.g., total string length across the key.
- `C_eq`: cost to check equality against one candidate key.

### 13.1. Reference cost table

| Scenario | Hashing / key-creation cost | Table lookup after hash | Total time to remember |
|---|---|---|---|
| Lookup by small machine int, O(1) hash/eq | O(1) | O(1) expected | **O(1) expected** |
| Lookup by **fresh** string of length m | O(m) to hash from scratch | O(1) expected probes, assuming few collisions and cheap eq | **O(m)** expected without hash cache |
| Repeat lookup with same hash-cached `str` object | Potentially O(1) hash fetch per implementation | O(1) expected, equality depends on compared object | **Can be near O(1)** under favorable conditions, not a general guarantee |
| Hash a tuple of k small ints | O(k) | O(1) expected probes | **O(k)** expected |
| Hash a k-field tuple, total uncached string length L | O(k+L) in model | O(1) expected probes | **O(k+L)** expected |
| Lookup when all N keys collide | Depends on key type | May compare O(N) candidates | **O(C_hash + N·C_eq)** worst case |
| Iterate entire map | No need to rehash entries during iteration | O(N) | **O(N)** |
| Snapshot all keys of map | No fresh-input hashing per key | O(N) scan/copy | **O(N)** extra time and space |
| Build table from N fresh keys of length m | Potentially O(Nm) for hashing alone | O(N) expected table work, plus amortized resize/rehash | **O(Nm)** in this model if uniform m |

These bounds are **models**, not promises across every key type, hash algorithm, and runtime. For instance, hashing a Python arbitrary-precision `int` scales with its machine-word count, not strictly O(1) for unbounded bit widths.

### 13.2. Expected, amortized, and worst-case are distinct concepts

- **Expected O(1)**: usually rests on hash distribution, collision handling, and reasonable load factor.
- **Amortized O(1)**: over a **sequence of operations**, occasional O(N) table expansions have their reallocation cost spread across many insertions.
- **Worst-case O(N)**: one operation can hit many colliding keys; for complex keys, multiply by equality cost.

Real total time for an operation can include **amortized resize, fresh hashing, slot probing, and long-value comparison**. Never conflate those three bounds just because they are commonly abbreviated to "hash maps are fast".

## 14. Comparing with non-hash-table alternatives

### 14.1. Linear array scan

Storing `N` `(key,value)` pairs in an unindexed array can inspect up to N keys per lookup:

\[
T_{\text{linear-search}}=O(N\cdot C_{eq})
\]

in the worst case. Yet arrays have great locality, minimal metadata overhead, and can suit when N is tiny or data is mostly scanned sequentially.

### 14.2. Balanced search tree

Storing keys in order inside a **balanced search tree** yields **O(log N) key comparisons** for lookup/insert/delete. Total time is O(log N · comparison cost) when per-comparison cost is bounded. Trees shine when **range queries**, **key ordering**, or minimum/maximum queries are needed.

Hash tables usually win on **exact-key lookup** under good hash distribution, yet do not natively support ordered queries like "all keys in `[a,b]`".

### 14.3. Secondary index on a composite-key field

Suppose keys are `(course_id, locale, revision)`, yet the application often queries **all locales for one course**, knowing only `course_id`. A dictionary keyed by the triple cannot return the whole group in O(1), since many keys may match.

A secondary index can be maintained:

~~~python
records = {
    ("DS-101", "vi", 3): "VI rev 3",
    ("DS-101", "en", 3): "EN rev 3",
    ("DS-102", "vi", 1): "VI rev 1",
}

by_course = {}

for (course_id, locale, revision), title in records.items():
    by_course.setdefault(course_id, []).append(
        (locale, revision, title)
    )

assert len(by_course["DS-101"]) == 2
~~~

In return, whenever `records` changes, `by_course` must also be updated. Do not confuse **looking up a full composite key** with **querying by a partial subset of fields**.

## 15. Practical applications

### 15.1. Multi-parameter caching

~~~python
lesson_cache = {}


def get_cached(course_id, locale, revision):
    return lesson_cache.get((course_id, locale, revision))


def put_cached(course_id, locale, revision, content):
    lesson_cache[(course_id, locale, revision)] = content


put_cached("DS-101", "vi", 3, "VI lesson content")
assert get_cached("DS-101", "vi", 3) == "VI lesson content"
assert get_cached("DS-101", "vi", 4) is None
~~~

Benefits:

- Clear key schema without ambiguous string concatenation.
- With fixed field count and small values, hashing/lookup is typically cheap.
- No need to create nested dictionaries when queries always supply all three fields.

Note that `None` represents a cache miss in this example **only if `None` is not a valid cached value**. If `None` can be cached validly, use a dedicated sentinel or check `key in cache` to tell them apart.

### 15.2. Frequency counting by attribute pair

Each event has `(course_id, locale)`. We want to count events per pair:

~~~python
from collections import Counter


events = [
    ("DS-101", "vi"),
    ("DS-101", "en"),
    ("DS-101", "vi"),
    ("DS-102", "vi"),
]

counts = Counter(events)

assert counts[("DS-101", "vi")] == 2
assert counts[("DS-101", "en")] == 1
assert counts[("DS-102", "vi")] == 1
~~~

Tuples serve directly as keys and `str` elements are hashable. If inputs mix `"VI"` and `"vi"` while business logic treats them identically, normalize **before** passing to Counter; do not expect the hash table to guess that rule.

### 15.3. Algorithm state by coordinates

When traversing a grid or state graph, a `(row, col)` position is a tiny composite key:

~~~python
visited = set()

start = (2, 3)
visited.add(start)

assert (2, 3) in visited
assert (3, 2) not in visited
~~~

Hashing two small machine integers costs O(1) in fixed-width models. In BFS/DFS, a set of coordinate tuples checks visited state fast in expectation, while a queue/stack drives **traversal order**, and the hash table handles **seen-state lookup**. This illustrates pairing data structures by role rather than forcing one structure to do everything.

## 16. Common mental pitfalls

**Mistake 1 — "Hash tables are always O(1) for every key."** Expected O(1) assumes cheap hash/equality; a fresh string of length m can cost O(m) for hashing alone.

**Mistake 2 — "Because hash returns an integer, computing the hash is also O(1)."** **Output** size does not dictate how much **input** must be read.

**Mistake 3 — "Every Python `hash(str)` call scans the whole string."** Standard CPython can cache hashes per `str` object; hashing from scratch and reading a cached hash are different cases.

**Mistake 4 — "`str` hash caching makes large tuples O(1) too."** Tuple hashing still processes its fields; k fields usually take O(k) combining work.

**Mistake 5 — "Two distinct keys must have distinct hashes."** Collisions are normal and do not break correctness when equality is handled properly.

**Mistake 6 — "Equal hashes mean equal keys."** No. Hashing filters/locates; **equality** distinguishes keys with matching hashes.

**Mistake 7 — "Any object with `__hash__` is fine as a key even if mutated freely."** Mutating hash/equality-contributing fields breaks table invariants.

**Mistake 8 — "Tuples are always hashable because tuples are immutable."** Tuples holding standard lists/dicts/sets are not hashable.

**Mistake 9 — "A frozen dataclass makes all nested values immutable."** `frozen=True` does not freeze a list or dict inside a field.

**Mistake 10 — "Joining keys with a `:` delimiter is safe enough."** If data contains the delimiter, two different field tuples can yield the same string; use tuples or unambiguous serialization.

**Mistake 11 — "Visually identical Unicode is automatically treated as the same key by Python."** Code-point representations can differ; normalize explicitly per business rules.

**Mistake 12 — "Python `hash()` works as a database-stored ID."** String hashes can be randomized per process and must not serve as durable identifiers.

**Mistake 13 — "Cryptographic hashes have zero collisions and run instantaneously."** Finite outputs cannot mathematically eliminate collisions; cryptographic hashes still take linear time in input size.

**Mistake 14 — "Knowing one field of a tuple key still looks up in O(1)."** Partial-key queries are not exact whole-key lookups; a secondary index may be needed.

## 17. Practice exercises with solution hints

### Exercise 1. Cost of hashing a long key

A table has N = 20 entries. Each query builds a fresh string of length m = 100,000 units and uses it as the lookup key. Why should you not claim the whole query runs in O(1) just because N is small?

**Answer:** Hashing a fresh string can scan m units, taking O(m), even though table probing is O(1) expected. Total work includes building the key, hashing, probing, and comparing as needed.

### Exercise 2. Hash/equality invariants

Suppose a key class compares two objects using `code.lower()`, yet `__hash__` uses unnormalized `hash(code)`. Which contract can break?

**Answer:** `"ABC"` and `"abc"` compare `==` under the class yet get different hashes, violating `a == b ⇒ hash(a) == hash(b)`. Normalize to the same representation in both equality and hash, or normalize upon key creation.

### Exercise 3. Ambiguous composite keys

Why can `left + right` not serve as a key for string pairs `(left,right)` without boundaries?

**Answer:** `("ab","c")` and `("a","bc")` both yield `"abc"`, collapsing to the same encoded key. Use tuples or length-prefixed serialization with clear conventions.

### Exercise 4. Hashable tuple or not?

Determine which keys can be used in a Python `dict`:

~~~python
k1 = ("DS-101", "vi", 3)
k2 = ("DS-101", ["vi", "en"])
k3 = (frozenset({"read", "write"}), 3)
~~~

**Answer:** `k1` is hashable; `k2` is not because it contains a list; `k3` is hashable if frozenset elements are hashable (here they are strings).

### Exercise 5. Long-tuple complexity

Key `K` is a tuple of k small machine integers. Analyze the cost of hashing from scratch and looking up in a well-distributed table.

**Answer:** Tuple hashing processes k components, costing O(k) in the model. Table probing is O(1) expected given the hash and cheap equality. Total O(k) expected; if k is a fixed constant, this simplifies to O(1) in N.

### Exercise 6. Collisions do not break correctness

A key class returns the same hash 7 for every instance, while equality distinguishes by ID. If three distinct IDs are inserted, can all three entries be stored? How can complexity degrade?

**Answer:** Yes, because the keys are unequal. Yet candidate comparisons can rise to O(N) because all collide, rather than O(1) expected under good distribution.

### Exercise 7. Unicode normalization

Why can `"\u00e9"` and `"e\u0301"` be two distinct Python keys? How do you treat them as the same key?

**Answer:** Their code-point sequences differ, so Python string comparison returns unequal. Normalize to the same Unicode form, e.g., `unicodedata.normalize("NFC", text)`, before inserting and looking up.

### Exercise 8. Key mutation

You insert `MutableKey("A")` whose hash depends on `code`, and then set `code="B"`. Is `table[key]` guaranteed to work?

**Answer:** No. Mutating hash/equality of a key inside a table breaks the contract. Use immutable keys or safely remove and re-insert before changing key representation.

### Exercise 9. Choosing structures for partial-key queries

A map stores `(course_id, locale, revision) → lesson`. The app often asks for all lessons of a `course_id` regardless of locale/revision. Is that automatically O(1) on the existing map?

**Answer:** No, because the full key tuple is unknown. You may have to scan the map in O(N) or maintain a secondary index `course_id → list of lessons`, syncing it whenever data changes.

### Exercise 10. Durable hashes

A system wants to persist content-revision identifiers across runs. Should Python's `hash(content)` be written to the database?

**Answer:** No. Built-in string hashes are not stable IDs across processes/versions. Use business IDs or a stable digest like SHA-256 over a canonicalized representation, with policies for uniqueness verification if needed.

### Exercise 11. Full lookup cost analysis

Suppose a fresh string key has length m, there are P hash-colliding candidates, and comparing each candidate has bound O(m). Write the total bound in the simple model.

**Answer:** O(m) to hash plus O(Pm) to compare, totaling **O((P+1)m)**, excluding probe-operation constants. If P is constant in expectation, total O(m); if P can grow to N, worst case O(Nm).

### Exercise 12. Tenant-aware key design

Two tenants share `course_id="DS-101"`, `locale="vi"`, `revision=1`. If the system uses the three-field tuple as a shared cache key, what happens and what must be added?

**Answer:** Two distinct resources map to **the same logical key**. Add a namespace/tenant ID, e.g., `(tenant_id, course_id, locale, revision)`. That is an **identity-design bug**, not a hash-function bug.

## 18. Process for choosing and validating hash map keys

Before finalizing a key schema, step through these questions:

1. **What is the logical identity?** A string, numeric ID, or field tuple? Are tenant, locale, revision, or entity type needed?
2. **How is equality defined?** Case-sensitive? Unicode NFC? Whitespace? Field order or set-member order?
3. **Is the key hashable and stable?** Avoid mutable structures altering hash/equality; inspect all tuple/dataclass components.
4. **Is key construction unambiguous?** Prefer structured types (tuple/dataclass); if serialized, use an unambiguous, versioned format.
5. **How long is the key?** Are normalization, encoding, tuple creation, fresh hashing, and comparison costs significant relative to table probing?
6. **Are key objects reused?** Optimizations like cached `str` hashes in a runtime can help, yet must not be treated as an interface guarantee.
7. **Is input trusted?** Bound lengths, counts, collision/DoS exposure, and processing resources.
8. **Are only full-key lookups needed, or partial/range queries too?** If filtering on one field or ordering is needed, consider secondary indices or balanced trees.
9. **Is a stable hash needed for storage/transmission?** Separate internal `hash()` for containers from stable digests for cross-system data.
10. **Which invariants must be tested?** Equal keys produce equal hashes; differing Unicode forms; hash collisions; nearly identical composite keys; keys with mutable fields; distinct namespaces.

When tuning performance, measure not only "`dict.get` time" but also **key-preparation time**, **bytes processed**, **key count**, **collision rate**, and **key-object reuse**. What you measure determines whether to switch structures, normalize once upfront, shorten keys, or add secondary indices.

## 19. Summary

**Hash tables do not make hashing free.** "Expected O(1) lookup" describes slot-locating efficiency under favorable assumptions; it **does not mean every string or composite key hashes in O(1)**.

- **Fresh strings of length m** typically take O(m) time to hash from scratch; CPython can cache hashes on immutable objects like `str`, yet that is a conditional implementation optimization.
- **k-field tuples** combine component hashes, typically costing O(k + sum of component hash costs); only fixed k with small components yields a reasonable O(1) model.
- **Collisions** are permitted: matching hashes do not suffice for equal keys. Under poor distribution, probes/comparisons can climb to O(N).
- **Keys must keep consistent and stable equality/hash** while stored in the table. Tuples containing unhashable elements and dataclasses with mutable fields require careful scrutiny.
- **Key design matters more than hash-function names**: field schema, unambiguous boundaries, Unicode/casefold, tenant scoping, and partial-query needs.
- **Internal hashes differ from long-term IDs**: Python `hash()` must not serve as a cross-process persistent identifier; use dedicated IDs or digests per storage rules.

When choosing how to store data, evaluate **hash computation cost, equality cost, collision handling, key stability, and real query patterns**. Understanding these factors helps pair hash tables with arrays, linked lists, stacks, queues, trees, heaps, and graphs in their rightful roles, instead of assuming anything labeled "hash" is instantaneous.
