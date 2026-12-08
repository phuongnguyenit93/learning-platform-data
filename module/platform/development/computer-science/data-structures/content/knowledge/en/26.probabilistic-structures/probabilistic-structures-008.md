# Count-Min Sketch for Element Frequency Estimation

In a high-volume data stream, a system may receive millions of events per minute yet only need to know roughly which keys occur frequently and their approximate counts. Storing a separate counter for every key in a hash table can consume memory proportional to the number of distinct keys. A **Count-Min Sketch (CMS)** is a probabilistic data structure that uses a compact counter matrix and hash functions to estimate element frequencies within bounded memory.

CMS fits streaming data such as page views, search queries, API requests, network events, or product mentions. With non-negative updates, the structure never underestimates true frequencies; it can overestimate when multiple keys collide into the same counter. Parameter choices let you control the additive error bound and guarantee probability.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to read invariants and evaluate time and space complexity to select the right structure. CMS illustrates using arrays and hash functions to process large-scale data when storing exact state per key is infeasible.

## 1. The Frequency Estimation Problem

Suppose a system receives an event stream:

~~~text
search, view, search, click, search, view, ...
~~~

For each key x, the true frequency f(x) is the number of times that key appears in the stream. A hash table can store key-counter pairs:

~~~text
frequency[x] = frequency[x] + 1
~~~

Hash table lookups and updates are typically fast, yet memory must store the key and counter for every distinct key. If a stream contains hundreds of millions of IP addresses, URLs, or query strings, distinct keys can grow too large.

CMS solves this by not storing keys. Each event merely updates a few counters selected by hash functions. When querying the frequency of key x, CMS recomputes the corresponding positions and combines those counters into an estimate.

This is a **point-frequency estimation** structure: it answers “roughly how many times has key x appeared?”. CMS does not maintain a list of seen keys, so it cannot enumerate all keys or find the most frequent keys without an auxiliary candidate-tracking mechanism.

## 2. Anatomy of a Count-Min Sketch

A standard CMS comprises:

1. A counter matrix with **d rows** and **w columns**. All counters start at 0.
2. d hash functions, one associated with each row, mapping keys to a column from 0 to w - 1.
3. An update and query rule using the same hash functions, matrix dimensions, and configuration.

Each row has its own hash function. For a key x, each function selects one counter in its respective row. Hash functions should distribute keys relatively uniformly; analytical guarantees typically assume a pairwise independent hash family or an equivalent suitable assumption.

Notation:

- **w:** number of columns, i.e., counters per row.
- **d:** number of rows, also the number of hash functions.
- **N:** total non-negative update weight processed.
- **f(x):** true frequency of key x in the stream.
- **estimate(x):** frequency estimated by CMS for x.

Each row acts as a different summary of the stream. A collision in one row can push a counter above the key's frequency, yet if the key collides with less traffic in another row, that row can yield an estimate closer to the true frequency.

## 3. Two Core Operations

### 3.1. Updating Frequency

When the stream receives a record with key x and increment weight c, CMS updates exactly one counter in each row:

1. For each row i, compute column `j = h_i(x)`.
2. Add c to the counter at row i, column j.
3. Repeat across all d rows.

For event-counting streams, c is typically 1. Using weights allows a single event to represent multiple hits, provided weights remain non-negative to preserve the one-sided guarantee of standard CMS.

~~~text
update(x, c):
    for i from 0 to d - 1:
        j = h_i(x)
        table[i][j] = table[i][j] + c
~~~

### 3.2. Estimating Frequency

To query key x:

1. Compute one column per row using the same hash functions used during updates.
2. Read the d counters at those positions.
3. Return the minimum among the d counters.

~~~text
estimate(x):
    result = +infinity
    for i from 0 to d - 1:
        j = h_i(x)
        result = min(result, table[i][j])
    return result
~~~

The name Count-Min comes from this operation: count into selected counters, then take the minimum. When updates only increment or leave counters unchanged, each queried counter holds at least x's contributions plus any colliding keys. Therefore, every selected counter is no less than the true frequency; taking the minimum reduces collision inflation.

## 4. Matrix and Query Example

Consider a matrix with 3 rows and 5 columns, column indices 0 through 4. Suppose hash functions produce for three keys:

| Key | Row 0 | Row 1 | Row 2 |
|---|---:|---:|---:|
| A | 1 | 3 | 0 |
| B | 1 | 2 | 4 |
| C | 3 | 3 | 2 |

The stream has 3 occurrences of A, 5 of B, and 2 of C. After updates, the matrix is:

| Row / Column | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Row 0 | 0 | 8 | 0 | 2 | 0 |
| Row 1 | 0 | 0 | 5 | 5 | 0 |
| Row 2 | 3 | 0 | 2 | 0 | 5 |

Key A is queried at counters 8, 5, and 3. CMS returns:

~~~text
estimate(A) = min(8, 5, 3) = 3
~~~

The true frequency of A is 3, so this example gives an exact answer. The first two rows had collisions with B or C, while the last row had no other key sharing A's position.

If an unseen key X is queried whose hashes map to columns 1, 2, and 4, CMS reads counters 8, 5, and 5:

~~~text
estimate(X) = min(8, 5, 5) = 5
~~~

The true frequency of X is 0, yet CMS estimates 5 because X collided with updated keys. This is an example of overestimation due to collisions. CMS cannot confirm a key ever appeared purely from a positive estimate.

## 5. Error Guarantees

With non-negative updates, CMS has two important properties:

- **Never underestimates:** `estimate(x)` is always greater than or equal to `f(x)`.
- **Bounded additive error with high probability:** with suitably chosen parameters, the excess above true frequency is bounded by a fraction of total stream weight.

Given two parameters:

- **ε (epsilon):** relative error factor against total weight.
- **δ (delta):** maximum failure probability of the guarantee.

A standard parameter choice is:

~~~text
w = ceil(e / ε)
d = ceil(ln(1 / δ))
~~~

With an appropriate hash family and non-negative updates, with probability at least **1 - δ**, a query for key x satisfies:

~~~text
f(x) <= estimate(x) <= f(x) + εN
~~~

Where N is the total weight across the entire stream. This is an additive error bound. For example, if N = 1,000,000 and ε = 0.01, the excess over true frequency is bounded by about 10,000 under the guarantee event above.

Probability 1 - δ applies to a single query under the analytical model and chosen hash family. When needing simultaneous guarantees over a large set of queries, consider parameter selection and failure probability allocation across the query set; do not interpret a single-query guarantee as an absolute commitment across all keys and streams.

### 5.1. Meaning of ε and δ

- Decreasing ε shrinks allowable error, requiring larger w and more memory.
- Decreasing δ lowers guarantee failure probability, requiring larger d.
- Increasing N increases the additive error bound εN. Hence, the same configuration can produce larger absolute errors as a stream grows longer.

ε is not a percentage error relative to each individual key. It multiplies total weight N. For rare keys, the additive error εN can be many times larger than the key's true frequency. That is why CMS is useful for tracking heavy traffic or finding very frequent keys, yet unsuitable when exact counts are required for rare keys.

## 6. Choosing Dimensions and Calculating Memory

Column and row counts are derived from the error budget:

- w is inversely proportional to ε.
- d grows logarithmically with 1/δ.
- Total number of counters is w × d.

Thus, the required counter count scales as:

~~~text
O((1 / ε) × ln(1 / δ))
~~~

If each counter uses B bits, matrix memory is approximately:

~~~text
memory_bits = w × d × B
~~~

Select counter bit width based on the maximum expected total weight. If counters can overflow, update results become wrong and mathematical guarantees cease to apply. With B-bit unsigned counters, the maximum value is `2^B - 1`; the system must choose B large enough, use expandable counters, or have clear saturation handling rules.

### 6.1. Configuration Example

Suppose a system targets:

- ε = 0.01.
- δ = 0.001.
- 64-bit integer counters.

We get:

~~~text
w = ceil(e / 0.01) = 272
d = ceil(ln(1000)) = 7
number_of_counters = 272 × 7 = 1,904
~~~

The matrix needs 1,904 counters. At 8 bytes per counter, counter storage takes 15,232 bytes, roughly 14.9 KiB, excluding hash functions and management structures. This capacity does not depend directly on the number of distinct keys in the stream; it is fixed upfront by ε, δ, and counter width.

## 7. Time and Space Complexity

With a matrix of d rows and w columns:

| Operation | Complexity | Explanation |
|---|---:|---|
| Initialization | O(wd) | Resets all counters to 0 |
| Update one key | O(d) | Computes d hashes and increments d counters |
| Query frequency | O(d) | Reads d counters and takes the minimum |
| Memory | O(wd) counters | Matrix size fixed by configuration |

These bounds treat evaluating one hash function and accessing one counter as constant-time operations. Practical runtime also depends on key normalization cost, hash functions, memory access, and synchronization under concurrent updates.

Because CMS does not store keys, memory does not grow with distinct key counts. In return, it cannot answer “which keys have this frequency?” without an auxiliary structure tracking candidates.

## 8. Applications: Frequency Tracking and Heavy Hitters

### 8.1. Online Event Analytics

A service can update a CMS on every page view, API request, or search query. The system periodically queries frequencies of keys of interest without maintaining exact counters across the entire key space.

For example, an API gateway monitor can estimate request counts per API key. If certain keys have high estimated frequencies, the system can flag them for rate-limit inspection or anomaly investigation. Actions impacting access rights or billing should rely on exact data or additional verification per business rules.

### 8.2. Finding Heavy Hitters

Frequent items are called heavy hitters. CMS can estimate the frequency of a candidate key and help rank known keys. However, the CMS matrix itself does not record which keys generated those counts. To find heavy hitters across a stream, CMS is typically paired with a candidate-tracking structure such as Space-Saving, a bounded hash map, or a suitable candidate algorithm.

A typical combined workflow:

1. Update CMS on all events for frequency estimation.
2. Update the candidate structure to retain a set of likely popular keys.
3. Use CMS to re-estimate candidates and rank them.
4. When exact counts are needed, verify top keys against raw data or an extra pass.

CMS handles frequency estimation; the candidate structure handles remembering which keys to examine. Those two responsibilities should not be conflated.

### 8.3. Merging Summaries

Two CMS instances can be merged by adding corresponding cells if they share row count, column count, hash functions, seeds, and key normalization rules. If one summary processed the first half of a stream and the other processed the second half, the summed matrix summarizes the entire stream.

~~~text
merge(A, B):
    require same dimensions and hash configuration
    for each row i:
        for each column j:
            A[i][j] = A[i][j] + B[i][j]
    return A
~~~

Matrices using different hash functions or configurations cannot be added directly because the same cell could represent different key groups. Also check for counter overflow after merging.

## 9. Negative Updates, Variants, and Limitations

### 9.1. Why Do Negative Updates Change Guarantees?

Standard CMS is analyzed for streams with non-negative updates. When updates only increment counters, each selected cell always holds the queried key's contribution plus non-negative noise from colliding keys. Thus, the minimum estimate never falls below true frequency.

If counters are decremented, a negative update on another key can lower a cell used by key x. A queried counter can then drop below x's current frequency, breaking the no-underestimation guarantee. Streams with both increments and decrements need a model or structure built for signed updates; standard CMS conclusions should not be carried over unchanged. Count Sketch is a common alternative considered for streams with negative updates.

### 9.2. Conservative Update

A variant called conservative update increments selected counters only if they currently equal the minimum among the counters that the key maps to. The idea is limiting unnecessary inflation of cells already elevated by collisions, which can improve empirical error on some data distributions.

This variant uses a different update rule than standard CMS and requires separate analysis, implementation, and evaluation. Do not swap standard updates for conservative updates while silently assuming every guarantee or assumption of another implementation still holds.

### 9.3. Collisions and Hash Distribution

If hash distribution is poor or data can deliberately trigger collisions, certain counters can grow rapidly and inflate estimates. Choose appropriate hashes, use controlled seeds or hash families, and monitor load as well as observed error. Increasing w reduces average collisions; increasing d provides more independent rows so the minimum has a better chance of avoiding noise.

### 9.4. Not a Replacement for Exact Data Stores

CMS does not store keys, cannot enumerate all elements, cannot return original records, and does not guarantee exact values per key. When business rules require auditable counts, transaction reconciliation, or exact billing, use an authoritative data source. CMS fits telemetry, monitoring, preliminary ranking, and decisions tolerant of quantified error.

## 10. Comparison with Related Structures

| Structure | Primary Question | Result and Trade-offs |
|---|---|---|
| Hash table / Hash map | Does the key exist and what is its exact count? | Stores keys and values; memory scales with key count |
| Bloom filter | Is the key definitely absent or possibly present? | Compact membership check; has false positives, does not estimate frequency |
| Count-Min Sketch | Roughly how many times did the key appear? | Frequency estimate; with non-negative updates, error is strictly one-sided upward |
| Count Sketch | What is frequency in streams with increments and decrements? | Uses random signs to handle signed noise; different guarantees and parameters |
| Space-Saving | Which keys are likely heavy hitters? | Tracks candidates within bounded memory; does not replace exact counters for all keys |

Pick the structure by the question to answer. Bloom filters screen existence; CMS estimates frequency; hash tables store keys and exact counts; heavy-hitter algorithms identify prominent keys in a stream.

## 11. Invariants and Implementation Notes

### Identical Hashing Configuration

All updates and queries must use the same row count, column count, hash functions, seeds, and key normalization. If an updater uses a different configuration than a querier, the system reads the wrong counters and invalidates guarantees.

### Non-Negative and Non-Overflowing Counters

For standard CMS, counters start at 0 and only increase by non-negative weights. Counters must be wide enough to hold the maximum total weight that could accumulate in one cell. Integer overflow can wrap a large count into a small number, corrupting results and creating artificial underestimates.

### Concurrent Updates

Multiple threads may update the same cell. Addition must be safe from data races via atomic operations, locks, or suitable partitioning. If updates are lost due to concurrent overwrites, the matrix no longer reflects the full stream and error guarantees cease to hold.

### Key Normalization

Normalization rules must match between updates and queries. For example, if the system treats uppercase and lowercase as the same key, convert to a canonical form before hashing. Likewise, URLs, Unicode, and whitespace require consistent conventions.

### Measuring Empirical Error

If a sample or data window can be counted exactly, compare CMS estimates against true frequencies. Tracking absolute error, error relative to total weight, memory usage, and update latency confirms the configuration remains suitable as stream distributions evolve.

## 12. Summary

Count-Min Sketch uses a d × w counter matrix and d hash functions to summarize a data stream. Each update increments one cell per row; each query takes the minimum across selected cells. With non-negative updates, estimates never fall below true frequencies and carry an additive error bound εN with probability at least 1 - δ when w and d follow the design formulas.

CMS has O(d) update and query time and O(wd) memory, independent of distinct key counts. Use it when estimating frequencies in large streams where quantified error is acceptable; pair it with a candidate structure to find heavy hitters, and keep an exact source for decisions demanding absolute counts.
