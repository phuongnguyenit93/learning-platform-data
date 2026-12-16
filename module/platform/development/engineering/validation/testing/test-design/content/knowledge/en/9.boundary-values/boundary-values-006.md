# Boundaries of Length, Item Count, Capacity, and Size

Boundary value analysis focuses on points where system handling can change. Defects commonly arise when developers use the wrong comparison operator, miscalculate units, miss an element by one, or check limits at the wrong time. Therefore, when testing bounded fields, testers must inspect values immediately below, right at, and immediately above the boundary.

This lesson focuses on four common limit groups in applications:

- **Length:** number of characters, bytes, or length units of a value.
- **Item count:** number of records, entries, selections, or items in a collection.
- **Capacity:** remaining capacity of a resource such as a classroom, storage quota, queue, or account limit.
- **Size:** size of a file, message, request, image, or transmitted and stored data.

These groups share the same boundary-value approach, yet require clarifying the exact unit, calculation method, and checking point. A value "equal to the limit" is expected to be valid only when business rules allow including that boundary.

## 1. Why Test at the Boundary?

Suppose the system specifies display names must be 3 to 30 characters long. The correct condition must be:

\[
3 \leq \text{length} \leq 30
\]

If source code accidentally checks greater than 3 instead of greater than or equal to 3, a 3-character name is rejected. If it checks less than 30 instead of less than or equal to 30, a 30-character name is rejected. Such defects may not surface when testing only an ordinary value like 10 characters.

For a boundary \(B\), important values are typically:

- \(B-1\): immediately below the boundary, if the data domain has a suitable discrete step.
- \(B\): right at the boundary.
- \(B+1\): immediately above the boundary.

For a valid domain with both lower limit \(L\) and upper limit \(U\), examine both sides:

| Position | Value | Purpose |
|---|---:|---|
| Below lower limit | \(L-1\) | Test rejection |
| At lower limit | \(L\) | Test handling of minimum value |
| Immediately above lower limit | \(L+1\) | Test interior valid domain |
| Immediately below upper limit | \(U-1\) | Test interior valid domain |
| At upper limit | \(U\) | Test handling of maximum value |
| Above upper limit | \(U+1\) | Test rejection |

This table illustrates an integer domain with step size 1. For decimals, time, file size, or strings, determine the smallest unit the system actually accepts before computing adjacent values.

Boundary testing is valuable because it targets error-prone points:

- Misusing operators \(<\), \(\leq\), \(>\), or \(\geq\).
- Incorrect rounding or unit conversion.
- Miscalculating used or remaining capacity.
- Truncating strings or files at the wrong position.
- Allowing limit overruns due to checking before data mutates.
- Inconsistent handling across UI, API, and storage.

## 2. Identifying Exact Boundaries Before Generating Data

Before writing test cases, read the rules and answer these questions:

1. What are the lower and upper limits?
2. Is the boundary counted as valid or invalid?
3. What is the unit of measure: characters, bytes, items, MB, MiB, pixels, or a business unit?
4. Is the value measured before or after normalization, encoding, compression, or conversion?
5. Where does the system enforce the check: browser, API, business service, or storage?
6. If data exceeds the limit, must the system reject, truncate, split, or handle it otherwise?
7. Does the limit apply to one field, one request, one user, or the entire system?
8. What happens when multiple operations concurrently claim the last remaining resource?

Do not pick limits by intuition. Values must come from confirmed requirements, API contracts, managed configurations, or authoritative operational rules.

### 2.1. Distinguishing Inclusive and Exclusive Limits

These two descriptions yield different outcomes:

- "No more than 30 items": allows exactly 30, i.e., \(n \leq 30\).
- "Fewer than 30 items": allows at most 29 if item count is an integer, i.e., \(n < 30\).

Similarly:

- "1 MiB and above": includes exactly 1 MiB.
- "Greater than 1 MiB": excludes exactly 1 MiB.
- "Between 1 and 10": still requires confirming whether both endpoints are included if prose or specs are unclear.

If documentation only states "maximum size 10 MB" without defining unit interpretation and calculation, clarify before locking the test oracle. In the examples below, limits are assumed explicitly to illustrate the method.

### 2.2. Determining the Smallest Step

Adjacent values depend on data resolution:

| Data type | Adjacent unit to use |
|---|---|
| Integer item count | 1 item |
| Currency stored in whole VND | 1 VND |
| Score allowing one decimal digit | 0.1 points |
| Time with millisecond precision | 1 millisecond |
| File size measured in bytes | 1 byte |
| Character count | 1 character counting unit per defined rule |
| Image dimensions | 1 pixel in width or height |

If the system stores currency in sub-units of VND or time at a different precision, use actual resolution. Do not generate integer \(B+1\) if the system can accept decimal values between \(B\) and \(B+1\).

## 3. Testing Length Boundaries

Length typically applies to names, titles, passwords, descriptions, identifiers, text fields, filenames, and message payloads. A field may specify minimum length, maximum length, or both.

### 3.1. Example: Display Name from 3 to 30 Characters

Suppose the confirmed rule states display names must be 3 to 30 characters long, inclusive on both ends. Values to test:

| Test case | Length | Expected result |
|---|---:|---|
| TC-LEN-01 | 2 | Reject as shorter than minimum |
| TC-LEN-02 | 3 | Accept |
| TC-LEN-03 | 4 | Accept |
| TC-LEN-04 | 29 | Accept |
| TC-LEN-05 | 30 | Accept |
| TC-LEN-06 | 31 | Reject as exceeding maximum |

Values 4 and 29 represent the interior of the valid domain. They confirm the system handles normal data between the two boundaries. If the equivalence partition is already covered by another representative value, you may optimize test count by risk.

Also test empty fields if rules allow or require distinct handling. An empty string can differ from a whitespace-only string; a string with spaces might be trimmed before calculating length. This behavior must be clearly defined in requirements.

### 3.2. Character Length Is Not Always Byte Count

A common source of defects is how the system counts length. "30 characters" can be interpreted as:

- Number of UTF-16 code units.
- Number of Unicode code points.
- Number of grapheme clusters that users perceive as single characters.
- Number of bytes after UTF-8 or another encoding.

For example, an accented Vietnamese character can be represented by a precomposed character or a base letter with a combining mark. An emoji can consist of multiple code points. Thus, two displayed strings with the same user-perceived character count can have different code unit or byte counts.

When requirements specify character limits, the team must define the counting method matching product behavior. A test suite can include:

- Simple ASCII strings.
- Accented Vietnamese strings.
- Unicode strings with combining marks.
- Emoji or non-BMP characters if supported by the product.
- Strings with leading, trailing, or consecutive spaces.

Do not assume every application must count by grapheme clusters. Use the agreed rule. If requirements limit only storage bytes, test encoded byte count rather than visible character count.

### 3.3. Normalization Before or After Length Checking?

A field may be normalized by trimming leading/trailing spaces, changing case, or applying Unicode normalization. Step ordering can affect outcomes.

For instance, if a name is trimmed before checking length, a 3-character string padded with spaces at both ends may still count as valid. Checking before trimming could produce a different outcome. Clarify processing order and create test cases for:

- Pre-normalization length right at the boundary.
- Post-normalization length right at the boundary.
- Strings with leading/trailing spaces that change length.
- Two Unicode representations with identical visual content.

### 3.4. Complete Length Test Case Example

**TC-LEN-05 — Accept display name at maximum length**

- **Related requirement:** Display name has 3 to 30 characters, inclusive on both limits.
- **Preconditions:** User is logged in and has permission to update name.
- **Data:** A valid string with exactly 30 characters per the agreed counting rule.
- **Execution steps:** Open profile page, enter the 30-character string, save changes, and reload profile.
- **Expected result:** System accepts update; full name is stored; upon reload, value is neither truncated nor altered outside normalization rules.

To verify an upper limit, seeing a "saved successfully" message alone is insufficient. Verify the value is stored and displayed intact, especially when UI and database have different length limits.

## 4. Testing Item Count Boundaries

Item counts commonly appear in shopping carts, participant lists, form selections, search results, records per page, attachments, or entries within a request.

Suppose an order allows 1 to 5 distinct products. Basic cases:

| Test case | Item count | Objective |
|---|---:|---|
| TC-COUNT-01 | 0 | Test empty list |
| TC-COUNT-02 | 1 | Test minimum count |
| TC-COUNT-03 | 2 | Test interior valid domain |
| TC-COUNT-04 | 4 | Test near upper limit |
| TC-COUNT-05 | 5 | Test maximum count |
| TC-COUNT-06 | 6 | Test exceeding limit |

Expected results must state whether the system rejects the entire operation, retains existing items, or allows partial acceptance. Never guess behavior when a request contains more items than allowed.

### 4.1. Distinguishing Item Count from Item Validity

A list can have a valid item count yet contain an invalid item. For example, an order has exactly 5 products, but one product code does not exist. These are two distinct test objectives:

- Number of items in the list.
- Validity of each item.

Design separate tests if rules for the two aspects differ. Also determine whether duplicates are allowed. Five elements in an array might represent only three distinct products if codes repeat; the limit could apply to total line items or unique products.

### 4.2. Pagination Boundaries

Pagination typically has a page-size limit, such as 1 to 100 records. Values to inspect:

- Page size equal to 0.
- Page size equal to 1.
- Page size equal to 2.
- Page size equal to 99.
- Page size equal to 100.
- Page size equal to 101.

Beyond page size, check actual record counts on the last page:

- Total records fewer than page size.
- Total records equal to page size.
- Total records one more than page size.
- Last page containing only one record.
- Requesting a page past the last page.

For instance, with 201 records and page size 100, page three has only one record. Test cases should verify no records are duplicated or skipped across pages, and total returned items never exceed page size.

### 4.3. Empty Lists and Maximum Lists

Empty lists must be distinguished from missing or null fields. APIs may interpret these three states differently:

- Omitting the list property.
- Sending an empty list.
- Sending the property with value null.

If the list is required, all three may be rejected yet still return different messages and error codes. If the API performs partial updates, a missing field might mean "no change", whereas an empty list means "clear all." Test according to the API contract.

## 5. Testing Capacity Boundaries

Capacity or quota describes the maximum amount of a resource that can be used. Unlike item counts in a single request, capacity usually depends on current system state and changes after each operation.

Examples:

- A classroom holds at most 30 students.
- An account has 10 GiB of storage.
- A queue accepts at most 1,000 messages.
- A user may create at most 20 projects.
- A warehouse has 50 units of a product.

### 5.1. Classroom Capacity Boundaries

Suppose a classroom has capacity for 30 students and no waitlist. States to test:

| Enrolled students before registration | Action | Expected result |
|---:|---|---|
| 28 | Register 1 more | Succeeds, 1 seat remaining |
| 29 | Register 1 more | Succeeds, reaches capacity 30 |
| 30 | Register 1 more | Reject, do not exceed capacity |
| 31 | Initial data exceeds limit | Handle per invalid-data rule |

Check post-operation state as well: registration count, remaining seats, class status, and student notification. If an operation is rejected, existing data must remain consistent per rules.

A simple formula can be used:

\[
\text{Remaining seats} = \text{Maximum capacity} - \text{Used seats}
\]

However, in real systems, "used" may include confirmed seats, temporarily held seats, or seats awaiting payment. Clarify which states consume capacity and when seats are released.

### 5.2. Testing Storage Quotas

Suppose an account has a 10 MiB quota. If 9 MiB is used and a 1 MiB file is uploaded, total usage reaches exactly 10 MiB. Uploading 1 more byte must trigger over-quota handling.

| Used storage | Upload size | Total after upload | Assumed result |
|---:|---:|---:|---|
| 9 MiB | 1 MiB | 10 MiB | Accept |
| 9 MiB | 1 MiB + 1 byte | 10 MiB + 1 byte | Reject |
| 10 MiB | 0 bytes | 10 MiB | Depends on empty-file rule |
| 10 MiB | 1 byte | 10 MiB + 1 byte | Reject |

This example assumes quota counts stored data with no reserved buffer. If the system also counts metadata, replicas, temporary files, or soft-deleted data not yet reclaimed, include those components in the test oracle.

### 5.3. Capacity Changing Over Time

Capacity is not always a static number. Other users may book seats, create records, or upload files while a test runs. Therefore, test cases must specify initial state and control data for reproducibility.

For concurrent operations near capacity, also test:

- When only one unit remains and two requests arrive together, at most one request is confirmed.
- Two duplicate requests from the same user do not consume capacity twice if business rules require uniqueness.
- Rejected requests do not reduce remaining capacity.
- Canceling or deleting a resource frees capacity at the right time.
- Retrying after failure does not create duplicate records or double-deduct quota.

These concurrency and consistency checks complement boundary analysis. Running single values sequentially cannot detect capacity overruns caused by resource contention.

## 6. Testing Size Boundaries

Size can apply to files, requests, messages, images, records, or stored data. Distinguish logical size from physical size after encoding, compression, or packaging.

### 6.1. Upload File Size

Suppose the system accepts files larger than 0 bytes and not exceeding 10 MiB. Then:

\[
1 \leq \text{fileSizeBytes} \leq 10 \times 1024 \times 1024
\]

Test values:

| Test case | Size | Expected result |
|---|---:|---|
| TC-SIZE-01 | 0 bytes | Reject if empty files are disallowed |
| TC-SIZE-02 | 1 byte | Accept if content and format are valid |
| TC-SIZE-03 | 2 bytes | Accept if content and format are valid |
| TC-SIZE-04 | 10 MiB - 1 byte | Accept |
| TC-SIZE-05 | Exactly 10 MiB | Accept |
| TC-SIZE-06 | 10 MiB + 1 byte | Reject |

Units must be stated unambiguously. MB usually denotes \(1,000,000\) bytes, whereas MiB denotes \(1,048,576\) bytes. If specs say "10 MB" while the system uses MiB or vice versa, effective limits differ. Never use MB, MiB, and bytes interchangeably.

### 6.2. Request and Message Size

An API may limit total request body size while individual fields inside the body have their own limits. Check both levels:

- A single field at maximum size.
- Total body at maximum size.
- Headers or metadata with their own limits.
- Decoded or decompressed content larger than transmitted data.
- Proxies, gateways, and target services with differing limits.

For instance, each product description allows up to 2 KiB, yet a request can contain 100 descriptions. A request can exceed the total limit even though every description is individually valid. Test cases must specify which component is responsible for rejection and what response is returned.

### 6.3. Image Dimensions

Images have at least two kinds of size to consider:

- File size in bytes.
- Image dimensions in pixel width and height.

Suppose the system allows images up to 4,000 pixels wide, 3,000 pixels high, and total pixels not exceeding 12 million. Checks should cover:

| Case | Width | Height | Total pixels | Objective |
|---|---:|---:|---:|---|
| Small valid image | 100 | 100 | 10,000 | Check normal data |
| Exact width boundary | 4,000 | 1,000 | 4,000,000 | Accept width boundary |
| Exceeds width boundary | 4,001 | 1,000 | 4,001,000 | Reject |
| Exact height boundary | 1,000 | 3,000 | 3,000,000 | Accept height boundary |
| Exceeds height boundary | 1,000 | 3,001 | 3,001,000 | Reject |
| Exceeds total pixels | 4,000 | 3,001 | 12,004,000 | Reject due to total pixels |

This example assumes all limits are inclusive. In practice, also test width and height simultaneously near their limits, as well as total pixels exceeding the limit even when each individual dimension remains valid. This catches defects that check each dimension separately while forgetting the total constraint.

### 6.4. Size After Transformation

Files or messages may be compressed, Base64-encoded, converted between formats, or augmented with metadata. Sizes before and after transformation can differ.

Determine precisely whether the limit applies to:

- Original data uploaded by the user.
- Data transmitted over the network.
- Data after decoding or decompression.
- Actual stored data.
- Temporary data during processing.

If the limit applies after decompression, a small compressed file can expand into massive data. Test cases should verify the agreed rule and ensure safe handling when expanded data crosses the threshold.

## 7. Combining Multiple Boundaries in One Feature

A single request can carry multiple simultaneous limits. For example, a project creation API specifies:

- Project name length 3 to 50 characters.
- Each project has 1 to 20 members.
- Each attachment does not exceed 5 MiB.
- Total attachment size does not exceed 20 MiB.

Testing every boundary combination causes test count to grow fast. Distinguish independent limits from interrelated ones.

A targeted test set can include:

| Test case | Project name | Members | Each file | Total files | Objective |
|---|---|---:|---:|---:|---|
| TC-PROJ-01 | 3 chars | 1 | None | 0 | Valid lower boundaries |
| TC-PROJ-02 | 2 chars | 1 | None | 0 | Below name lower boundary |
| TC-PROJ-03 | 50 chars | 20 | 5 MiB | 20 MiB | Valid upper limits |
| TC-PROJ-04 | 51 chars | 1 | None | 0 | Exceeds name upper boundary |
| TC-PROJ-05 | 10 chars | 21 | None | 0 | Exceeds member limit |
| TC-PROJ-06 | 10 chars | 5 | 5 MiB + 1 byte | 5 MiB + 1 byte | Exceeds single-file limit |
| TC-PROJ-07 | 10 chars | 5 | Each file valid | 20 MiB + 1 byte | Exceeds total limit |

TC-PROJ-03 is a valid combined boundary only if rules permit all upper limits simultaneously and files can total exactly 20 MiB. Prepare real data satisfying this condition. If total size is calculated differently, adjust data and expectations.

When conditions can interact, use decision tables to pick combinations to test. When many attributes are independent, pairwise techniques can reduce combinations, though they do not replace testing key individual boundaries and high-risk combinations.

## 8. Designing Boundary Value Test Cases

A boundary test case must provide enough information for others to create exact data and verify results accurately.

Recommended fields:

| Component | Content |
|---|---|
| Test case ID | Unique identifier |
| Requirement ID | Source requirement or limit rule |
| Subject under test | Field, list, quota, file, or resource |
| Boundary tested | Lower limit, upper limit, or capacity |
| Unit and resolution | Characters, bytes, items, MiB, pixels, milliseconds... |
| Input value | Specific value immediately below, at, or immediately above boundary |
| Preconditions | Existing data, state, and required permissions |
| Execution steps | Actions to submit or produce value |
| Expected result | Accept, reject, state, data, and impacts |
| Evidence | Response, record, log, or observed value |
| Partition link | Related equivalence partition ID if applicable |

Example:

**TC-UPLOAD-06 — Reject file one byte larger than 10 MiB limit**

- **Related requirement:** Uploaded files have maximum size 10 MiB, including exactly 10 MiB.
- **Preconditions:** User has upload permission; sufficient quota remains; file format and content are valid.
- **Data:** File with size exactly 10 MiB + 1 byte.
- **Execution steps:** Open upload feature, select test file, and submit request.
- **Expected result:** System rejects due to size limit exceeded; no complete file created; quota not deducted; response states exact cause per UI or API contract.
- **Evidence:** Source file size, API or UI response, and post-operation data state.

When a test case is rejected, verify there are no unintended side effects. For instance, part of a file might have been written to storage, or quota might have been deducted before the system detected the overrun.

## 9. Practical Boundary Testing Workflow

Apply the following workflow:

1. **Read source rules:** identify bounded fields or resources and the rule owner.
2. **Confirm boundaries:** state lower limit, upper limit, and boundary inclusivity.
3. **Confirm units:** define counting method, conversion, and resolution.
4. **Establish initial state:** especially for quota, capacity, existing item counts, or stored data.
5. **Create near-boundary data:** prepare values immediately below, right at, and immediately above each key boundary.
6. **Test interior cases:** select at least one representative value inside the valid domain.
7. **Test interactions:** consider multiple simultaneous limits, concurrent processing, and data transformation steps.
8. **Execute and verify:** check response, stored data, resource state, and side effects.
9. **Trace and update:** link test cases to requirements, equivalence partitions, and found defects; update when limits change.

### 9.1. Pre-Execution Checklist

- Are exact limits and boundary inclusivity confirmed?
- Are units of measure and resolution clear?
- Can data immediately below, at, and immediately above boundaries be constructed?
- Is initial state controlled and reproducible?
- Are empty, missing, null, and zero values distinguished where needed?
- Is data checked after normalization, encoding, or transformation?
- Are response and data state verified after rejection?
- Have aggregate limits and concurrent operations been considered?
- Do test cases have IDs and links to source requirements?

## 10. Common Mistakes

**Testing only interior domain values:** A normal value may be accepted without revealing defects at limits. Add values immediately below, at, and immediately above boundaries.

**Failing to determine boundary inclusivity:** "At most 10" and "less than 10" behave differently at exact 10. Clarify before determining Pass/Fail.

**Confusing units:** 10 MB and 10 MiB are not equal; visible character count and byte count also differ. State units and conversions explicitly.

**Checking only single-item sizes:** A request can contain individually valid items whose total size exceeds the limit. Test both individual and aggregate limits.

**Ignoring initial resource state:** Testing quota without knowing prior usage yields non-reproducible outcomes. Prepare controlled initial data and state.

**Not checking post-rejection effects:** The system might return an error yet still persist partial data or deduct quota. Verify state after the operation.

**Ignoring concurrent operations:** Two requests claiming the final unit of capacity can cause overruns. Add concurrency tests when resources are shared.

**Generating too many untargeted combinations:** Testing every combination wastes time without adding proportional value. Select combinations from business interactions and risk, while ensuring every critical boundary has test evidence.

**Failing to update tests when limits change:** A small change from 10 MiB to 15 MiB can invalidate old test data, expected results, and coverage. Review test cases linked to that rule.

## Conclusion

Boundary testing of length, item count, capacity, and size helps uncover defects where a system switches from acceptance to rejection or alters processing behavior. Testers must clearly define limits, units, resolution, calculation methods, and initial state; build data immediately below, at, and immediately above boundaries; and verify both post-operation impacts and multi-limit interactions. When test cases trace to requirements and use reproducible data, teams can accurately evaluate system behavior at critical limits.
