# Merging Probabilistic Structures and Parameter Compatibility Conditions

In distributed systems, data is often partitioned across shards, workers, or time intervals. Each partition processes data locally and builds a probabilistic structure to save memory: a Bloom filter for membership, HyperLogLog for distinct counts, Count-Min Sketch for frequencies, or MinHash/KMV for representative set samples. To obtain a global result, we must **merge** the local structures.

Two structures sharing the same name cannot be combined arbitrarily. Merging is valid only when they share data semantics, key normalization, hash functions, seeds, and compatible structural parameters. Even when compatible, merge semantics differ: Bloom filters and HyperLogLog typically represent set union; Count-Min Sketch sums frequencies; reservoir sampling requires knowing source stream sizes. Using the wrong merge operator can silently corrupt results without raising a program error.

This lesson belongs to the **Probabilistic Structures** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data structure fundamentals across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while studying invariants, operations, and time/space complexity to select suitable structures. This lesson focuses on **merging probabilistic structures and parameter compatibility conditions**, covering Bloom filter unions, HyperLogLog, Count-Min Sketch, KMV/MinHash, and reservoir sampling.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why distributed systems need to merge local probabilistic structures.
2. Distinguish set union, frequency addition, signature merging, and sample merging.
3. Identify compatibility prerequisites before merging.
4. Explain Bloom filter bitwise OR and limits when parameters differ.
5. Merge HyperLogLog via register-wise maximum.
6. Merge Count-Min Sketch via counter-wise addition and understand duplicate data effects.
7. Merge KMV/MinHash when hashes and signature sizes are compatible.
8. Explain why reservoir samples require source size metadata.
9. Distinguish commutative, associative, and idempotent merges.
10. Design versioned metadata to block incompatible merges.
11. Handle mismatches in precision, width, depth, hash count, and storage formats.
12. Choose a merge strategy suited to semantics and workload.

## 2. What Problem Does Merging Solve?

Suppose data is split across two partitions:

```text
Worker A processes dataset A  --->  Sketch A
Worker B processes dataset B  --->  Sketch B
                                       |
                                       v
                                 Merge(A, B)
                                       |
                                       v
                                Global Sketch
```

We want the global result to match building one probabilistic structure over the combined data, without shipping all raw records over the network.

For example:

- Two Bloom filters can be ORed to represent the union of seen elements.
- Two HyperLogLogs can take register-wise max to estimate the union's cardinality.
- Two Count-Min Sketches can add counters to represent total frequencies.
- Two KMV sketches can union sample hashes and keep the k smallest values.

The crucial point is that **a merge operator must reflect the intended operation on the original data**. “Combining two arrays” is not a sufficient semantic definition.

## 3. Four Types of Merge Semantics

Before writing code, identify the target data semantics:

| Semantics | Question on Underlying Data | Example Structures | Merge Operator |
|---|---|---|---|
| Set union | Did the element appear in at least one source? | Bloom filter, KMV | Bitwise OR or hash-sample union |
| Union cardinality | How many distinct elements are in the union? | HyperLogLog | Register-wise max |
| Frequency sum | What is the total occurrence count per key? | Count-Min Sketch | Counter-wise addition |
| Sample/signature merge | What is a representative sample or signature of the union? | MinHash, reservoir | Component-wise min or weighted merge |

These operations are not interchangeable. For instance, the distinct count of two sets can be smaller than the sum of their cardinalities if the sets overlap:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Therefore, adding two separate cardinality estimates generally does not produce the cardinality of the union.

## 4. Merging Is Not Concatenating Data

A probabilistic structure is typically a lossy compressed representation. You cannot arbitrarily concatenate the bytes of two structures and treat the result as representing the combined dataset.

A valid merge must:

1. Use the same element definition and data domain.
2. Apply the exact operator supported by the structure.
3. Preserve internal structural invariants after merging.
4. Retain or update metadata and error estimates.

If a structure lacks an exact merge for the desired semantics, the safe alternative may be shipping raw data to rebuild, or choosing a mergeable structure instead.

## 5. General Compatibility Contract

Before merging two structures, verify the following metadata groups.

**Algorithm Identity**

- Same structure type: a Bloom filter cannot merge directly with a HyperLogLog.
- Same variant and internal conventions.
- Same format version or a well-defined version converter.

**Data Semantics**

- Same key type and canonicalization rules.
- Same byte encoding rules.
- Same time semantics, tenant, namespace, or domain.
- Same handling of nulls, case sensitivity, and Unicode.

**Hashing**

- Same hash algorithm and version.
- Same seed or hash key set.
- Same domain separation and ordering of hashes across dimensions/rows.
- Same mapping from hash values to indices.

**Structural Parameters**

- Same bit count, hash count, precision, width, depth, or sample size, depending on structure.
- Same rounding and indexing conventions.
- Same counter/register types and overflow rules.

**History and State**

- Know whether sketches represent disjoint partitions or overlapping snapshots.
- Know whether the structure supports repeated merges.
- Know element counts, weights, or timestamps required for merging.

## 6. Hashing and Key Normalization Are Foundational

Suppose worker A lowercases keys before hashing while worker B preserves uppercase. The same logical key produces different hashes:

```text
"User-42" --canonicalize lowercase--> "user-42" --hash--> hA
"User-42" --keep original---------> "User-42" --hash--> hB
```

When merging hash-based structures, the two workers no longer agree on the representation of the same element.

A hash specification should record:

- Algorithm name and version.
- Seed or key.
- Encoding (e.g., UTF-8).
- Key canonicalization/version.
- Domain separation, e.g., row 0 and row 1 hashes using separate namespaces.
- Modulo or bit-prefix extraction rules.

Do not record only a bare hash name string if it leaves seed, encoding, and key processing ambiguous.

## 7. Shape Parameters Must Be Compatible

Even with identical hashing, differing structural dimensions invalidate direct merges.

| Structure | Shape Parameters That Usually Must Match |
|---|---|
| Bloom filter | m bits, k positions/hashes, hash specification |
| HyperLogLog | precision p, `2^p` registers, hash specification, and rank convention |
| Count-Min Sketch | width w, depth d, per-row hash seed/mapping, counter type |
| KMV | sample count k, hash range/normalization, and bottom-k retention rule |
| MinHash | component count, permutation/hash seed order, and signature convention |
| Reservoir sample | sample size, sampling algorithm, source element count, and weight metadata |

Do not use casting or padding tricks to “force two arrays to the same size”. You need a conversion proved to preserve meaning, or you must rebuild the sketch.

## 8. Bloom Filters: Merging via Bitwise OR

A Bloom filter has an m-bit array. Each element turns on k corresponding bits. If two filters share m, k, and hash specification, set union is represented by bitwise OR:

\[
\boxed{B_{A\cup B}[i]=B_A[i]\lor B_B[i].}
\]

At every position:

- If either filter has a 1 bit, an element may have turned on that position.
- OR keeps a 1 bit whenever at least one source turned it on.

After merging, if an element belongs to A or B, all its hash positions were on in that source filter and remain on in the result. Hence OR preserves the no-false-negative property of standard Bloom filters for the union, provided input filters are valid and compatible.

False positives can still occur, and the merged filter's FPR is typically higher than each individual component filter.

## 9. Compatibility Conditions for Merging Bloom Filters

Two Bloom filters can be directly ORed only if they share:

1. `m`: bit count and bit-array layout.
2. `k`: hash positions per key.
3. Hash algorithm, seed, and version.
4. Key canonicalization/serialization rules.
5. Position-generation rules, including hash order and modulo.

Incompatible examples:

- Filter A has m = 1,000,000; filter B has m = 2,000,000.
- Same m but different k.
- Same m, k but different seeds.
- One worker hashes UTF-8 while another hashes UTF-16.

In these cases, byte-wise OR may execute cleanly at the machine level, yet no longer guarantees accurate union representation.

## 10. FPR After Merging Bloom Filters

If the union contains `n_U` distinct elements and the filter has m bits and k hash positions, FPR is approximately:

\[
p_U\approx\left(1-e^{-kn_U/m}\right)^k.
\]

If A and B are disjoint, `n_U = n_A + n_B`. If duplicates exist across sources:

\[
n_U=|A\cup B|<n_A+n_B.
\]

You cannot simply sum insertion counts from two workers to get union distinct elements when data may overlap.

You can also measure actual occupancy q as the fraction of 1 bits in the merged filter and estimate:

\[
\hat p\approx q^k.
\]

This is an estimate assuming query hashes are sufficiently uniform and independent. It is useful for monitoring, though not a substitute for empirical FPR testing on representative absent queries.

## 11. HyperLogLog: Merging via Register-Wise Max

HyperLogLog (HLL) estimates distinct element counts. An element's hash is split into:

- A bit prefix selecting a register.
- Remaining bits computing rank, usually based on the position of the first 1 bit.

Each register stores the largest rank observed. When merging two compatible HLLs:

\[
\boxed{M_{A\cup B}[j]=\max(M_A[j],M_B[j]).}
\]

Every element from A or B updated its corresponding register in its source sketch. Taking `max` preserves the largest value observed by either source. The resulting register state matches processing the union dataset, provided hashing and register conventions match.

Register-wise `max` is commutative, associative, and idempotent:

\[
\max(a,b)=\max(b,a),\qquad
\max(\max(a,b),c)=\max(a,\max(b,c)),
\]

\[
\max(a,a)=a.
\]

Therefore, merges can proceed across multi-level trees and retry the same shard without inflating registers.

## 12. HyperLogLog Precision

An HLL has precision p and register count:

\[
m=2^p.
\]

Higher precision uses more registers and typically lowers relative error. For standard HLL, relative standard error is approximately:

\[
\frac{1.04}{\sqrt{m}}.
\]

To merge directly, two HLLs must share the same precision and hash/rank convention.

Some libraries support **downsampling** a high-precision HLL to lower precision using register folding algorithms. That is a structured conversion, not arbitrarily discarding half the registers. Lost information cannot be recovered to upsample a low-precision HLL to high precision. Downsample only when the library explicitly supports it and both sketches share compatible hash specifications.

## 13. Count-Min Sketch: Merging via Counter Addition

Count-Min Sketch (CMS) estimates key frequencies. The structure is a d × w matrix; each row has its own hash function. Updating key x with weight c increments one counter per row.

If two sketches share w, d, and per-row hashes, they can merge by summing corresponding cells:

\[
\boxed{C_{A+B}[r][j]=C_A[r][j]+C_B[r][j].}
\]

Addition represents the sum of the frequency vectors of both streams:

\[
f_{A+B}(x)=f_A(x)+f_B(x).
\]

This is accurate when combining contributions from two sources. If the two sources are overlapping snapshots containing the same events, addition double-counts shared events.

Unlike Bloom OR and HLL max, CMS addition is **not idempotent**:

\[
C+C=2C\ne C.
\]

Retrying a merge on the same shard without deduplication will double frequencies.

## 14. Count-Min Sketch Compatibility and Error

Two CMS instances must share:

- Width w and depth d.
- Hash function/seed for every row in matching row order.
- Key canonicalization rules.
- Counter type and overflow policy.
- Update convention, e.g., increment-only vs. supporting negative updates.

For standard CMS with non-negative frequencies, common parameter choices are:

\[
w=\left\lceil\frac{e}{\varepsilon}\right\rceil,\qquad
d=\left\lceil\ln\frac{1}{\delta}\right\rceil.
\]

Additive estimation error is typically bounded by `ε ||f||_1` with probability at least `1-δ`, under standard CMS assumptions.

When merging two compatible CMS instances, counter matrices sum and total weights `||f||_1` sum as well. Never add sketches with mismatched row seeds, as a cell in row 0 of the two matrices would represent different hash groupings.

## 15. KMV: Merging Minimum Hashes

KMV (k-minimum values) maps elements via a normalized hash into `[0, 1)` and retains the k smallest distinct hash values. This bottom-k sample represents the dataset.

To merge two KMVs sharing hash specification and k:

1. Take the union of stored hash values.
2. Deduplicate matching hashes.
3. Sort ascending.
4. Keep the k smallest values.

\[
KMV_k(A\cup B)=bottom_k(KMV_k(A)\cup KMV_k(B)).
\]

Because the bottom-k sample of the union can only come from the bottom-k samples of its subsets, this merge preserves the exact sample required for the union. Duplicate elements across sources have identical hashes deduplicated, making the merge idempotent.

If two sketches have different sample sizes, you can lower the target k to no more than the smaller sample size by truncating to bottom-k. You cannot recover discarded hashes to enlarge sample size.

## 16. MinHash: Merging Signatures via Component-Wise Min

MinHash produces a signature of s components, each being the minimum value under a corresponding hash/permutation:

\[
sig_j(A)=\min_{x\in A}h_j(x).
\]

Signature of the union:

\[
\boxed{sig_j(A\cup B)=\min(sig_j(A),sig_j(B)).}
\]

Thus, two MinHashes with identical component counts, hash/permutation ordering, and encoding rules can merge by taking the component-wise minimum.

MinHash is commonly used to estimate Jaccard similarity:

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|}.
\]

Merging signatures yields the signature of the union; it does not directly produce an intersection signature or identify exact common elements. To estimate similarity, retain compatible individual signatures for comparison.

## 17. Reservoir Sampling: Why Are Source Sizes Needed?

Reservoir sampling maintains a uniform random sample of size k from a stream of N elements, giving every element equal selection probability.

Suppose worker A processed `N_A` elements and worker B processed `N_B` elements, each keeping its own reservoir. You cannot simply concatenate the two reservoirs and pick k items uniformly out of 2k, because that gives both sources equal weight even when source sizes differ vastly.

For instance, if A saw 1 million records and B saw 100 records, the combined sample should come overwhelmingly from A, whereas unweighted uniform picking from two equal-sized reservoirs would give B excessive representation.

An exact merge when `N_A`, `N_B` are known and both reservoirs are uniform samples:

1. Draw the number of items to take from A via a hypergeometric distribution:

\[
X_A\sim Hypergeometric(N_A,N_B,k).
\]

Here the population has `N_A + N_B` elements with `N_A` belonging to A; we draw k items and `X_A` is how many come from A.

2. Randomly pick `X_A` elements from reservoir A.
3. Pick `k - X_A` elements from reservoir B.
4. Combine both selections into the global reservoir.

This method needs special handling when total elements are under k, or a source has fewer items than requested. It also assumes a defined mergeable reservoir algorithm; not every random sample can be merged solely from its sample list.

## 18. Cuckoo Filters and Structures Without Simple OR

A Cuckoo filter stores fingerprints in buckets and uses alternate-location rules when buckets fill. Two filters cannot merge via bitwise OR like Bloom filters: the same cell may hold different fingerprints, and bucket placement depends on relocation histories.

To merge two datasets:

- If original data remains, build a new filter and re-insert elements.
- If only fingerprints exist, a specialized merge algorithm designed for the variant is needed, handling duplicates, bucket overflow, and fingerprint collisions.
- Never concatenate bucket arrays or overwrite slots blindly.

General lesson: a structure can support membership yet still lack a safe direct merge operator.

## 19. Algebraic Properties of Merge Operators

Three properties are particularly useful in distributed systems:

- **Commutative:** merge order does not change the result.
- **Associative:** merges can be grouped into trees.
- **Idempotent:** merging the same input multiple times leaves the result unchanged after the first time.

| Structure | Merge Operator | Commutative | Associative | Idempotent |
|---|---|---:|---:|---:|
| Bloom filter | Bitwise OR | Yes | Yes | Yes |
| HyperLogLog | Register-wise max | Yes | Yes | Yes |
| Count-Min Sketch | Counter addition | Yes | Yes | No |
| KMV | Hash union then bottom-k | Yes | Yes | Yes |
| MinHash | Component-wise min | Yes | Yes | Yes |
| Reservoir sample | Weighted/random merge | Depends on algorithm and tie-breaking | Depends on algorithm | Should not be assumed |

Commutativity and associativity enable multi-tier distributed merges. Idempotence is vital for retries in at-least-once delivery pipelines. When a merge is non-idempotent like CMS, deduplicate shards/batches by ID or use transactional checkpoints to avoid double counting.

## 20. Disjoint Partitions vs. Overlapping Snapshots

A question to answer before merging is: do the two sketches represent disjoint data or overlapping snapshots?

| Scenario | Bloom OR | HLL Max | CMS Addition |
|---|---|---|---|
| Two disjoint partitions | Structurally valid set union | Structurally valid union cardinality | Accurate total frequencies |
| Two overlapping snapshots | Union membership remains valid | Union cardinality remains valid | Overlap is double-counted |
| Repeated merge of same shard | Unchanged after first merge | Unchanged after first merge | Counters double-increment |

For Bloom/HLL, merging represents set union, so duplicates are not double-counted under set semantics. For CMS, addition represents summed events; if unique-record counts are needed, deduplicate or use a structure with set semantics.

## 21. Parameter Mismatches: Convert or Rebuild?

When parameters differ, classify them:

**Defined Conversions Exist**

- Certain high-precision HLLs can downsample to lower precision via standard folding.
- Larger bottom-k KMV can truncate to a smaller k if the hash universe matches.
- Some sketch formats provide official version-upgrade tools.

**Lost Information Cannot Be Recovered**

- Low-precision HLL cannot upsample to high precision with accuracy matching original data.
- Small KMV samples cannot reconstruct a larger bottom-k.
- Bloom filters cannot lower lost FPR merely by changing m or k; they lack key lists to rehash.
- Narrow/shallow CMS matrices cannot be expanded accurately into larger matrices without original data or extra information.

**No General Safe Conversion**

- Bloom filters with different m, k, or hash seeds must not be directly ORed.
- CMS with different row seeds must not be added cell-by-cell.
- MinHash with different permutations must not take component-wise min.

When no documented converter exists, reject the merge instead of guessing conversions.

## 22. Metadata to Store with Every Sketch

A sketch serialization format can carry metadata such as:

```json
{
  "kind": "bloom",
  "format_version": 2,
  "hash_spec": {
    "algorithm": "blake2b-128",
    "seed_id": "membership-v3",
    "encoding": "utf-8",
    "canonicalization": "user-key-v2"
  },
  "parameters": {
    "m_bits": 9585058,
    "k": 7
  },
  "semantics": "set-membership",
  "source": {
    "partition_id": "shard-17",
    "epoch": 42
  }
}
```

This is an illustrative metadata structure, not a mandatory schema for every library. Depending on the structure, include precision, width/depth, row seeds, counter width, sample size, total weight, estimator version, or source item counts.

Metadata should not expose secret seeds in plaintext if the seed is a security key; store an ID referencing a managed secret/config instead. However, that ID must resolve to the exact same configuration during merging.

## 23. Compatibility Checks Before Merging

A merge API should validate compatibility before mutating any state:

```text
MERGE(left, right):
    if left.kind != right.kind:
        reject "different sketch kinds"

    if left.format_version is unsupported:
        reject "unsupported version"

    if left.semantics != right.semantics:
        reject "different data semantics"

    if left.hash_spec != right.hash_spec:
        reject "incompatible hashing"

    if not PARAMETERS_COMPATIBLE(left, right):
        reject "incompatible parameters"

    validate source/epoch and duplicate policy
    result = TYPE_SPECIFIC_MERGE(left, right)
    validate result invariants
    return result
```

Validate all metadata upfront, then construct a fresh result. Avoid partially mutating `left` only to discover halfway through that `right` is incompatible.

## 24. Python Illustration: Three Different Merge Operators

The code below focuses on semantics and parameter guards. It uses integers to represent Bloom bitsets, register lists for HLL, and integer matrices for Count-Min Sketch. Hashing and item updates are omitted to highlight the merge operations.

```python
class IncompatibleSketch(ValueError):
    pass


class BloomBits:
    def __init__(self, m, k, hash_spec, bits=0):
        if m <= 0 or k <= 0 or bits < 0 or bits.bit_length() > m:
            raise ValueError("invalid Bloom bitset parameters")
        self.m = m
        self.k = k
        self.hash_spec = hash_spec
        self.bits = bits

    def merge(self, other):
        if not isinstance(other, BloomBits):
            raise IncompatibleSketch("expected another BloomBits")
        if (self.m, self.k, self.hash_spec) != (
            other.m, other.k, other.hash_spec
        ):
            raise IncompatibleSketch("Bloom parameters do not match")
        return BloomBits(
            self.m, self.k, self.hash_spec, self.bits | other.bits
        )


class HLLRegisters:
    def __init__(self, precision, hash_spec, registers):
        if precision < 0:
            raise ValueError("precision must be non-negative")
        self.precision = precision
        self.hash_spec = hash_spec
        self.registers = list(registers)
        if len(self.registers) != 1 << precision:
            raise ValueError("register count must equal 2**precision")

    def merge(self, other):
        if not isinstance(other, HLLRegisters):
            raise IncompatibleSketch("expected another HLLRegisters")
        if (self.precision, self.hash_spec) != (
            other.precision, other.hash_spec
        ):
            raise IncompatibleSketch("HLL precision/hash do not match")
        merged = [
            max(a, b)
            for a, b in zip(self.registers, other.registers)
        ]
        return HLLRegisters(self.precision, self.hash_spec, merged)


class CountMin:
    def __init__(self, width, depth, row_hash_spec, table=None):
        if width <= 0 or depth <= 0:
            raise ValueError("width and depth must be positive")
        self.width = width
        self.depth = depth
        self.row_hash_spec = tuple(row_hash_spec)
        if len(self.row_hash_spec) != depth:
            raise ValueError("one hash specification is required per row")
        self.table = (
            [[0] * width for _ in range(depth)]
            if table is None else [list(row) for row in table]
        )
        if len(self.table) != depth or any(
            len(row) != width for row in self.table
        ):
            raise ValueError("table shape does not match width/depth")

    def merge(self, other):
        if not isinstance(other, CountMin):
            raise IncompatibleSketch("expected another CountMin")
        if (self.width, self.depth, self.row_hash_spec) != (
            other.width, other.depth, other.row_hash_spec
        ):
            raise IncompatibleSketch("Count-Min parameters do not match")
        merged = [
            [a + b for a, b in zip(row_a, row_b)]
            for row_a, row_b in zip(self.table, other.table)
        ]
        return CountMin(
            self.width, self.depth, self.row_hash_spec, merged
        )
```

The three examples show the same method name “merge” carrying different operators:

- Bloom: OR to represent membership union.
- HLL: max to represent union register state.
- CMS: addition to represent summed frequencies.

In real systems, add checks for format version, hash normalization, counter overflow, duplicate sources, and input bounds. `hash_spec` in real systems must be normalized structured metadata, not an arbitrary label.

## 25. Example Testing Merges and Retries

```python
bloom_a = BloomBits(1024, 4, "hash-v1", bits=0b0011)
bloom_b = BloomBits(1024, 4, "hash-v1", bits=0b1100)
merged_bloom = bloom_a.merge(bloom_b)
print(bin(merged_bloom.bits))
# 0b1111

hll_a = HLLRegisters(precision=2, hash_spec="hash-v1",
                     registers=[1, 0, 3, 2])
hll_b = HLLRegisters(precision=2, hash_spec="hash-v1",
                     registers=[0, 2, 1, 4])
merged_hll = hll_a.merge(hll_b)
print(merged_hll.registers)
# [1, 2, 3, 4]

cms_a = CountMin(2, 2, ("row-0", "row-1"),
                 [[1, 2], [3, 4]])
cms_b = CountMin(2, 2, ("row-0", "row-1"),
                 [[5, 6], [7, 8]])
merged_cms = cms_a.merge(cms_b)
print(merged_cms.table)
# [[6, 8], [10, 12]]
```

Merging Bloom or HLL with the same input again leaves results unchanged. Merging CMS again adds counters a second time. Pipeline retry policies must account for this.

## 26. Hierarchical Merging in Distributed Systems

With many workers, merges can form a tree:

```text
        Global Sketch
           /      \
        Merge    Merge
        /  \      /  \
       A    B    C    D
```

If the merge is associative, grouping does not affect the outcome. If also commutative, worker arrival order does not matter either. Bloom OR, HLL max, and CMS addition share both properties when parameters match.

Still, retries require checking idempotence. For Bloom/HLL, re-merging the same sketch does not change state. For CMS, you must:

- Attach `partition_id` and `epoch` to each sketch.
- Track batches already applied.
- Use transactions/checkpoints or deduplication keys.
- Avoid re-adding data when consumers receive duplicate messages.

## 27. Versioning and Upgrading Structures

In long-lived deployments, one worker may run a newer library version while another runs an older version. Even when structure names match, hash conventions, register encodings, or estimators can change.

Distinguish:

- **Format version:** byte serialization layout.
- **Algorithm version:** internal update/merge rules.
- **Hash specification version:** algorithm, seed, encoding, canonicalization.
- **Estimator version:** how sketch state translates to an estimate.

Two sketches may have merge-compatible state while using different estimators; merged data remains valid while displayed figures differ. Conversely, two sketches with identical byte formats but different hash seeds are semantically incompatible.

Safe upgrades typically read the old version, transform via an official converter, verify invariants, and only then allow merging with the new version.

## 28. Common Pitfalls

| Mistake | Consequence | Correct Approach |
|---|---|---|
| ORing Bloom filters with different m or k | Can cause false negatives or broken membership | Require identical hashing config and dimensions |
| Merging same dimensions with different seeds | Same key maps to different bits | Compare hash specifications |
| Adding HLL cardinalities across shards | Double-counts overlaps | Merge registers via max |
| Adding CMS from overlapping snapshots | Double-counts repeated events | Define semantics and deduplicate |
| Retrying CMS merges without idempotency keys | Counters double-increment | Track applied partition/epoch |
| Taking max of CMS counters instead of adding | Loses one source's contributions | Use addition for total frequency |
| Adding HLL registers | Breaks cardinality semantics | Use register-wise max |
| MinHash with different permutations | Components no longer align | Verify hash/permutation order |
| Merging uniform reservoirs from unequal shards blindly | Sample skews toward small shard | Use weighted merge knowing `N_i` |
| Upsampling precision from small sketches | Fabricates non-existent information | Rebuild or accept lower precision |
| Neglecting canonicalization | Identical logical keys hash differently | Normalize consistently before hashing |
| Checking only class names | Misses version/shape/hash mismatches | Validate full metadata |
| Mutating one side before checking compatibility | Half-broken state on merge failure | Validate upfront, build new result |
| Assuming all sketches are mergeable | Outputs may be meaningless | Check each algorithm's merge contract |

## 29. Practice Exercises

**Exercise 1 — Semantics.** Why does merging two probabilistic structures require knowing the intended operation on the original data?

**Hint:** Set union, cardinality, total frequency, and sampling have distinct semantics.

**Exercise 2 — Bloom.** Can two Bloom filters with identical m, k but different seeds be directly ORed?

**Hint:** No; identical keys can map to different positions.

**Exercise 3 — HLL.** Which operation is applied to corresponding registers during merge?

**Hint:** Take the max.

**Exercise 4 — Count-Min.** Why is CMS merge via addition non-idempotent?

**Hint:** Adding the same matrix again doubles the counters.

**Exercise 5 — Overlap.** Can two HLLs representing overlapping snapshots merge to estimate the cardinality of their union?

**Hint:** Yes; register-wise max represents union and handles duplicates naturally.

**Exercise 6 — KMV.** How are two compatible bottom-k sketches merged?

**Hint:** Union the hashes, deduplicate, and keep the k smallest values.

**Exercise 7 — MinHash.** What must match to take component-wise min?

**Hint:** Same component count, hashes/permutations, and component ordering.

**Exercise 8 — Reservoir.** Why must source element counts be known when merging reservoirs?

**Hint:** To allocate sample proportions by source size rather than giving every shard equal weight.

**Exercise 9 — Precision.** Can a low-precision HLL be upgraded to high precision by duplicating registers?

**Hint:** No; fine-grained information has already been lost.

**Exercise 10 — Metadata.** List at least four fields to check before merging.

**Hint:** Kind/version, hash spec, seed, dimensions, precision, semantics.

**Exercise 11 — Retries.** In an at-least-once pipeline, which structures in the table can be re-merged safely using their standard operators?

**Hint:** Bloom OR, HLL max, KMV union, and MinHash min are idempotent; CMS addition is not.

**Exercise 12 — Structure Choice.** You need the combined distinct count across multiple overlapping shards. Which structure from the examples should you use?

**Hint:** HyperLogLog merged via register-wise max.

## 30. Pre-Merge Checklist

Before every merge operation, verify:

1. **Kind:** do both objects share sketch type and variant?
2. **Semantics:** do you need set union, frequency sum, cardinality, or sample union?
3. **Version:** are format, algorithm, and estimator versions compatible?
4. **Canonicalization:** are keys normalized identically?
5. **Encoding:** are byte encoding and serialization identical?
6. **Hash:** do algorithm, seed, key, and domain separation match?
7. **Shape:** are m, k, precision, width, depth, or sample size compatible?
8. **Indexing:** do row/register ordering and modulo/index conventions match?
9. **Counters:** are numeric types, signedness, and overflow policies compatible?
10. **Overlap:** are sources disjoint partitions or overlapping snapshots?
11. **Idempotency:** does re-merging alter the result?
12. **Metadata:** are partition ID, epoch, source size, or total weight present?
13. **Conversion:** if parameters differ, is there a documented converter?
14. **Validation:** does the merged result preserve invariants?
15. **Retry:** does the pipeline deduplicate batches when merging is non-idempotent?
16. **Fallback:** if incompatible, can you rebuild from raw data?

## 31. Summary

**Merging probabilistic structures is valid only when the merge operator matches data semantics and both structures have compatible parameters.** Bloom filters use bitwise OR for union membership; HyperLogLog uses register-wise max for union cardinality; Count-Min Sketch sums counters for total frequency; KMV unions minimum hashes; MinHash takes component-wise min; reservoir samples require weighted merges using source sizes.

Before merging, verify algorithm type, version, canonicalization, encoding, hash/seed, dimensions, precision, row/register order, and source metadata. Carefully distinguish overlapping snapshots from disjoint partitions: Bloom/HLL express union and handle duplicates naturally, while CMS addition can double-count overlaps. Also distinguish commutativity, associativity, and idempotence when designing retries and hierarchical merges.

When parameters are incompatible, convert only via a defined semantics-preserving algorithm; otherwise reject the merge or rebuild from raw data. **Compatibility metadata is part of the probabilistic structure itself, not optional auxiliary data to ignore.**
