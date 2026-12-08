# Export size restriction

An export request can be fully authorized yet still exhaust memory, tie up workers, fill file storage, or produce an amount of data exceeding what the organization permits. Limiting record counts solely in the UI is insufficient: callers can modify parameters, select many columns, place a very long cell into a report, or submit many concurrent jobs.

This lesson belongs to the **Export Security** chapter in business logic security. The goal is to design authoritative limits, enforce them as data is actually generated, and maintain proper state, quotas, download permissions, and outcomes when limits are exceeded.

The running example is exporting purchase requests and approval history for a tenant.

## 1. Identify which quantity is being limited

"Export size" is not a single number.

| Quantity | Risk to control |
|---|---|
| Source object count | Broad queries, excessively large business scope |
| Output row count | One-to-many joins or multiple sheets multiplying rows |
| Column and field count | Expanding fetched data and file generation cost |
| Single value length | One cell or document consuming excessive memory |
| Encoded byte count | Actual artifact size |
| Pre- and post-compression size | Small transfer files containing huge expanded content |
| Intermediate resources | Buffers, staging files, workbook data, or images |
| Total across parts and jobs | Splitting to evade limits or fill storage |
| Execution time and concurrent jobs | Exhausting workers, holding snapshots or connections too long |

Do not use string character count as the file byte count. Encoding, delimiters, escaping, headers, footers, and format structures can all increase size.

If publishing a limit in MB or MiB, state the unit clearly and use it consistently. Configuration values, counters, quotas, and messages must not interpret units differently.

### 1.1. Request count does not equal report row count

One request with multiple approval decisions can produce multiple rows after a join. A limit of 1,000 requests does not automatically cap output rows at 1,000.

Choose the right quantity for each limit. Metadata should also distinguish `sourceObjectCount`, `outputRowCount`, and `outputBytes` when they are used.

### 1.2. Size limits do not replace authorization

A file with only one row can still contain another tenant's data. Tenant, scope, visibility, and projection predicates must be applied before fetching or counting data.

Do not run a global count and use that total to report a size error to a caller who has no right to know it.

## 2. Server-determined limits

A request may propose a maximum row count, format, or column set. The server must compute the effective limit from policy and actual permissions.

```text
Effective limit:
    does not exceed dataset policy
    does not exceed actor and tenant scope
    does not exceed format and infrastructure limits
    does not exceed remaining granted quota
    accepts client proposal only if within supported range
```

Only take `min` when limits share the same quantity and unit. Do not take `min` between row counts and byte counts, or between storage quota and time limits.

Fields such as `maxRows`, `unlimited`, `ignoreQuota`, or `adminMode` do not grant permission to raise limits.

### 2.1. Limit bounds must be recorded on the job

An export plan may store:

```text
authoritative tenant and actor
effective dataset, filter, and projection
format and encoding rule version
maxSourceObjects
maxOutputRows
maxEncodedBytes
maxCellSize or value limits
maxIntermediateStorage
quotaReservationRef
policyVersion
exceedBehavior
```

These values are protected from arbitrary modification. Workers must not pull a different limit from an unverified message.

If policy changes while a job is waiting, define how to preserve, tighten, or re-evaluate it. Do not treat a missing value as unlimited.

### 2.2. Do not bypass limits by switching formats

CSV, spreadsheets, documents, or archives consume resources differently. Choosing another format must not bypass column permissions, quotas, or aggregate limits.

A small compressed file does not prove its uncompressed or processed content is within limits. Place guards at layers meaningful to the actual pipeline.

Final file limits do not automatically bound every buffer or temporary file a library may allocate earlier.

## 3. Estimate upfront, enforce actually during generation

Preflight checks are useful to reject clearly oversized requests early. However, counts and estimates can differ from actual output due to changing data, joins, cell lengths, or format structures.

Do not treat a preflight check under the threshold as permission to generate unbounded data.

A flow may look like:

```text
authenticate and lock scope
    → compute limits from policy
    → preflight within permitted scope if needed
    → reserve quota per protocol
    → generate private artifact with actual counters
    → check format finalization as well
    → publish if all conditions remain satisfied
```

### 3.1. Check row counts before accepting a row past the threshold

If the limit is N rows, reading further to see whether more data exists must be done in a controlled manner.

Upon detecting the (N+1)-th row, apply `exceedBehavior`. Do not write it and still claim the file is within limit N.

An unauthorized source row must not be counted or written as a valid row just to finish a loop.

### 3.2. Bytes must be measured at the right point

For encoded byte limits, the counter must observe the actual bytes emitted by the formatter. Counting field lengths before escaping is insufficient.

Account for headers, newlines, sheet names, or trailers that the format may emit. A file exceeding the threshold during finalization is still over the limit.

In compression pipelines, multiple counters may be needed: logical or intermediate content, uncompressed bytes, and compressed artifact. Do not let one small layer hide another layer exceeding policy.

### 3.3. Block oversized individual values early

Streaming many rows does not guarantee a single row will not require excessive allocation. Limits on values, field counts, attachments, or nested structures must match the risk.

Do not truncate meaningful fields such as amounts, transaction codes, or approval references just to fit memory. Data changes must follow contract, not serve as a workaround for resource errors.

## 4. Choose behavior when limits are exceeded

| Behavior | What must be guaranteed |
|---|---|
| Reject the entire export | Do not publish a partial file as a complete result |
| Return a capped set | Contract clearly states incomplete data and selection order |
| Split into multiple parts | Manifest, total size, permissions, and quota cover all parts |
| Prompt to narrow filters | Do not automatically drop filters or alter scope to get a different result |

In the main example, exceeding the limit causes the job to fail with no downloadable artifact.

### 4.1. Do not truncate silently

If a user requests a full report, a file containing only the first N rows must not be labeled as completely exported.

If the product permits limited exports, provide metadata such as `limitReached` or `completeness` per contract. Do not disclose out-of-scope data totals just to describe what was omitted.

### 4.2. Splitting into parts must not lose aggregate limits

Each part being under threshold does not ensure the sum of parts is permitted. Bound and identify the same logical export unit.

Also consider multiple jobs fetching the same range to evade quotas. The quota scope must match the business scope the organization actually intends to control.

If parts are published incrementally, state clearly that results may be partial. Do not promise all-or-nothing semantics if earlier parts are already downloadable.

## 5. Quotas under concurrency and errors

Two jobs can both observe available capacity and then together exceed the total. Reading quota before creating a job is insufficient if claiming capacity is not atomic.

Reservations can be tracked by tenant, actor, and resource type using an appropriate atomic protocol.

Two usable models:

- Reserve an authorized ceiling upfront, then settle against actual results.
- Allocate incrementally before writing more, disallowing exceeding granted allocation.

If reserving only by estimate, when actual data exceeds expectations, request more or stop. Do not treat a low estimate as permission to exceed quota.

### 5.1. Distinguish logical quota from physical storage

A failed job might have no published result yet still leave staging files behind.

If quota measures physical bytes still in existence, do not fully release that allocation until cleanup is confirmed or it is moved into a managed staging budget.

If quota measures accepted job runs, calculation may differ. Use clear names and contracts instead of a single counter for all purposes.

### 5.2. Prevent cleanup from deleting the wrong files

Files are tied to the authoritative tenant, job, and attempt. Cleanup processes only objects in permitted states.

After an ambiguous publication failure, reconcile whether the artifact was validly referenced before deleting it.

Do not use client-supplied paths or prefixes for storage cleanup.

## 6. Java example: byte counter on the actual write path

This is pseudocode using Java syntax. `ByteSink` and the exception types are illustrative application ports, not APIs of a specific formatting library.

```java
final class BoundedByteSink {
    private final ByteSink delegate;
    private final long maximumBytes;
    private long completedBytes;

    BoundedByteSink(ByteSink delegate, long maximumBytes) {
        if (maximumBytes <= 0) {
            throw new InvalidExportPolicy("INVALID_BYTE_LIMIT");
        }
        this.delegate = Objects.requireNonNull(delegate);
        this.maximumBytes = maximumBytes;
    }

    void append(byte[] encodedChunk) {
        Objects.requireNonNull(encodedChunk);

        long remaining = maximumBytes - completedBytes;

        if (encodedChunk.length > remaining) {
            throw new ExportLimitExceeded("ENCODED_SIZE_LIMIT");
        }

        delegate.append(encodedChunk);
        completedBytes += encodedChunk.length;
    }

    long completedBytes() {
        return completedBytes;
    }
}
```

Comparing against `remaining` avoids integer overflow during addition checks. The class invariant is that `completedBytes` never exceeds `maximumBytes` across completed `append` calls.

However, a write error can occur after the underlying sink has received a partial chunk of bytes. The counter above does not by itself prove the exact physical size of a failed file. Cleanup and quotas must reconcile staging artifacts per protocol.

### 6.1. Place guards at the right layer

The formatter must write all output bytes through the guard, including headers and finalization. There must be no side write path bypassing the sink.

If the format requires intermediate files before building the final artifact, apply separate limits to those intermediates. A wrapper at the final upload step does not protect memory consumed earlier by the formatter.

If compressing or packaging, determine which guard measures pre-compression, which measures the final file, and which limit applies to each layer.

### 6.2. Coordinate row counts and values

The generation loop can do:

```text
for each permitted row:
    check remaining permission for a new row against maxOutputRows
    check value limits and projection
    encode through guarded writer
    record completed row per contract

finalize format through the same guard
verify artifact completeness
check job state, permissions, and publication conditions
publish reference if everything passes
```

Do not save `READY` immediately upon writing the last row if footers or packaging steps can still fail.

Recorded row counts also need clear semantics if the writer fails mid-row. An in-memory counter does not replace verifying artifact completeness.

## 7. States, side effects, and responses when limits are exceeded

A lifecycle may distinguish:

```text
QUEUED → RUNNING → READY
                 → LIMIT_EXCEEDED
                 → FAILED
                 → CANCELLED
```

Names are illustrative. What matters is that `LIMIT_EXCEEDED` has no download path like `READY` in a reject-whole-export contract.

An error may return a safe code such as `EXPORT_ROW_LIMIT` or `EXPORT_BYTE_LIMIT`, along with allowed scope-narrowing hints. Do not echo the row contents that just crossed the limit if doing so unnecessarily repeats sensitive data.

### 7.1. Do not stream first and check whole-file size later

If a response has already streamed bytes to the client, detecting a limit breach afterward cannot recall what was already sent.

If the requirement is to issue only a complete artifact within limits, use private staging and an appropriate publication gate.

If the product chooses interruptible streaming, it must document partial-data semantics and enforce limits directly on the send path. That is not equivalent to rejecting the whole export before publication.

### 7.2. Byte limits do not replace auditing and download authorization

A `READY` artifact still needs proper tenant, download permissions, expiration, and job linkage.

Audits can store `policyVersion`, granted limits, completed measurements, limit-exceeded outcomes, job, and attempt. Do not log the entire offending payload.

Retrying a job must not raise the ceiling. Switching API endpoints or keys must not bypass aggregate limits.

## 8. Testing ways limits can be exceeded

| Scenario | What to verify |
|---|---|
| Client increases maxRows or enables unlimited | Does not exceed authoritative policy |
| Data equals the exact threshold | Accepted if all other conditions and finalization pass |
| One byte or one row over the threshold | Behavior matches exceedBehavior; no false complete result published |
| Multi-byte characters present | Measures actual encoded bytes rather than character count |
| Header or footer pushes over threshold | Guard still blocks; job does not become READY |
| Very large single cell | Resource limit triggers before uncontrolled allocation |
| Join multiplies row counts | Output row limit still holds |
| Preflight lower than actual data | Runtime guard is not bypassed |
| Compression produces small file from huge content | Content and intermediate limits still hold |
| Multiple jobs race for quota | Do not jointly consume ungranted resources |
| Splitting across multiple files or jobs | Aggregate limit still follows defined scope |
| Sink fails after partial write | Partial file not published; quota and cleanup reflect known facts |
| Publish succeeds but response lost | Valid artifact not deleted and no duplicate contract-violating job created |
| Job cancelled before publish | Over-limit or stale file does not become READY |
| Out-of-scope caller requests preflight count | Does not leak counts or unauthorized metadata |
| Policy or quota source unavailable | Missing values are not treated as unlimited |

### 8.1. Inspect state after errors

Re-read the job, artifact, quota reservation, publication reference, and download permissions. Asserting an exception alone does not prove no file was exposed.

If private staging remains awaiting cleanup, verify it has no normal download path and is accounted for properly in resources. Do not claim deletion completed when it has not actually been confirmed.

Test failures at finalization, upload, publication writes, and lost post-commit responses. These failure points can leave different resource states behind.

### 8.2. Test contract consistency

In reject-whole-export mode, no partial artifact is ever issued as complete.

In limited-export mode, completeness and selection order must be accurate. With multi-part exports, manifests must list exact published parts and totals must not evade quotas.

Tests must use data with sufficient diversity in cardinality, length, and encoding. A fixture with only short strings and one row per object fails to exercise key limit-breach paths.

## 9. Practice exercise

Design an export for purchase requests with multiple approval decisions, supporting CSV and a packaged format.

1. Define limits by object, row, byte, value, intermediate resources, and total quota.
2. Choose the policy source and how to handle clients requesting ceiling overrides.
3. Distinguish estimates from runtime measurements.
4. Place guards where headers, body, finalization, and compression layers are all visible.
5. Define `exceedBehavior` and non-downloadable states.
6. Diagram reservation, settlement, staging, and cleanup on error.
7. Write test cases for two jobs racing for quota, one huge cell, and a footer pushing over the limit.
8. Identify facts to reconcile when upload or publication outcomes are ambiguous.

An effective limit must be measured and enforced at the exact resource it protects. Policies, quotas, and artifact lifecycles must work together so an oversized request cannot turn into published partial data, uncounted resources, or broader granted export privileges.
