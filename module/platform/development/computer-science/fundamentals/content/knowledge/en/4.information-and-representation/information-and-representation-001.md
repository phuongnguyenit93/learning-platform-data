# Distinguishing Data, Information, Meaning, and Interpretive Context

A program receives the number `350`. What does this number represent? It could be 350 milliseconds of server response time, 350 products in stock, 350 currency units, or an identifier. If the program only stores the digits, it does not yet have enough basis to answer "is 350 good or bad?", "should an alert be raised?", or even "what unit does 350 belong to?".

In computer science, computers store and process **representations of data**: bits, bytes, strings, numbers, records, tables, and many other structures. To turn those representations into useful conclusions, system designers must specify **what the data is about**, **the rules of interpretation**, and **the usage context**. Clearly distinguishing **data**, **information**, **meaning**, and **context** helps avoid mistakes right from the steps of information representation, algorithm construction, API design, and database querying.

## Learning Objectives

After this lesson, you can:

1. Distinguish the four concepts using pragmatic definitions and a running example.
2. Explain why the same bit sequence or character string can be interpreted into different values and conclusions.
3. Identify the minimum contextual information: type, unit, source, timestamp, business rules, and scope of applicability.
4. Break down a record from a real-world system into raw data, processing results, meaning, and limitations of conclusions.
5. Design a data contract and check for errors such as missing data, wrong units, confused status codes, or over-inference from a single observation.

## 1. Where Do the Four Concepts Differ?

Within the scope of information system design, the following working definitions can be used:

| Concept | Core Question | Example |
| --- | --- | --- |
| **Data** | What values or representations are recorded, transmitted, or stored? | `350`, `200`, `"2026-11-29T09:00:00Z"` |
| **Information** | After being placed into structure and processed, what does the data tell us about an object or event? | An API request returned HTTP 200 and took 350 ms |
| **Meaning / Semantics** | What is that value, label, or result **understood to mean** according to the conventions and rules of the problem domain? | HTTP 200 indicates the request was processed successfully at the protocol level; 350 ms is the observed latency |
| **Interpretive Context** | What conditions determine or constrain how it is understood and what conclusions are drawn? | The unit is ms; this is a single call to a specific service; the alert threshold is 300 ms; measurement timestamp and scope of the metric |

In everyday usage, "data" and "information" are sometimes used almost synonymously. Here we **distinguish them by their role in processing** to design programs more clearly. There is no universal rule that data is always "meaningless": a record with field names and units already contains considerable semantic information. Conversely, a computed result can still be useless if it lacks provenance or is misinterpreted.

### Example: Reading the Same Value Across Four Layers

Suppose a monitoring system logs an event:

```json
{
  "service": "catalog-api",
  "route": "/tim-kiem",
  "latency_ms": 350,
  "http_status": 200,
  "observed_at": "2026-11-29T09:00:00Z"
}
```

- **Data:** a JSON object with five key–value pairs, in which `latency_ms` has the numeric value `350`.
- **Extracted information:** a request was recorded at the stated timestamp, responding with HTTP status 200 and a latency of 350 ms.
- **Conventional meaning:** `http_status: 200` means "OK" according to HTTP status codes; `latency_ms` is duration in milliseconds, distinct from record count or data size.
- **Context for evaluation:** under the **illustrative rule** "flag as slow if over 300 ms", this request is flagged as slow; if the threshold is 500 ms, it is not flagged as slow. A single request is not sufficient to claim that *the entire service* is slow.

Thus, the same value 350 can contribute to **different conclusions** when the evaluation purpose changes. Context is not a "decorative add-on" appended after computation; it is often a prerequisite for understanding the data correctly from the start.

## 2. From Bits to Information: Layers of Representation

Computers operate with binary states and represent data as bits. A **bit** takes the value 0 or 1; a **byte** typically consists of 8 bits. By itself, a sequence of bits does not uniquely specify whether it is text, a number, an image, audio, or part of a more complex structure.

```mermaid
flowchart TD
    A["Stored or transmitted bits/bytes"] --> B["Encoding conventions and data types"]
    B --> C["Structured values: numbers, strings, records"]
    C --> D["Schema, units, and domain rules"]
    D --> E["Information about an object or event"]
    E --> F["Interpretation by goal and context"]
    F --> G["Bounded conclusion or decision"]
```

The diagram illustrates **a common flow of interpretation**, not that each layer automatically turns data into truth. In practice, assumptions at every step can be wrong: misreading a data type, decoding text incorrectly, using the wrong unit, or assigning the wrong meaning to a status code.

### 2.1. Same Byte, Multiple Interpretations

The bit sequence `01000001` has the numeric value **65** when viewed as an 8-bit unsigned binary integer. If interpreted according to ASCII, that byte represents the character **`A`**:

| Representation | Applied Convention | Interpreted Value |
| --- | --- | --- |
| `01000001` | 8-bit unsigned binary integer | 65 |
| `0x41` | Hexadecimal notation for the byte | 65, the exact same byte above |
| Byte `0x41` | ASCII character table | Character `A` |
| Text string `"65"` | Digit characters in a file | Two characters `6` and `5`, not yet an integer type |

The numeric value 65 and the letter `A` **are not the same type of information** even though they can originate from the same byte. A program needs a **decoding convention** before it can process them correctly.

For example, in UTF-8, the character `A` is encoded with the byte `0x41`; the character `á` (U+00E1, precomposed form) is encoded with two bytes `C3 A1`. Counting bytes is not always equivalent to counting characters visible to the user. The same displayed character can also be represented by different sequences of Unicode code points, so text processing, length calculation, and matching may require appropriate normalization rules.

### 2.2. Data Type Is Also Part of Context

Compare the following values:

```text
42       integer
42.0     floating-point number in common notation
"42"     string of two characters
true     boolean value
"true"   string of four characters
```

Changing the type can change the **valid operations** and **processing semantics**. For example, `"4" + "2"` in many languages is string concatenation yielding `"42"`, whereas `4 + 2` is arithmetic addition yielding `6`. Therefore, beyond the visible value, a specification must state **which type** the system expects.

Some values look like numbers but are actually **identifiers**: postal code `"00123"`, class code `"007"`, or phone numbers. Casting them to integers can strip leading zeros or cause the program to apply meaningless arithmetic operations. For identifiers, a string type is usually more appropriate.

### 2.3. Data Structures Add Relationships

Two isolated values `200` and `350` do not show how they relate to each other. When placed into a record:

```json
{
  "http_status": 200,
  "latency_ms": 350
}
```

Field names and structure add information: one value is an HTTP code, and the other is latency. If records are attached to each `request_id`, we also know which values belong to **the same request**. If there are relational tables linking requests, users, and services, data structures describe additional relationships; however, designing relationships does not by itself guarantee that the recorded content reflects reality.

## 3. Meaning Emerges from Conventions, Problem Domain, and Purpose

A system can read the bytes correctly and parse the JSON accurately yet still **misunderstand the business domain**. The reason is that values must be mapped into an agreed-upon semantic domain.

### 3.1. Same Label, Different Meanings

| Observed Data | First Interpretation | Second Interpretation | What Else Needs to Be Stated |
| --- | --- | --- | --- |
| `"M"` | Shirt size M | Classification code in a catalog | Field name, code table, domain of use |
| `7.5` | Score on a 10-point scale | Score on a 100-point scale | Grading scale, evaluation policy |
| `30` | 30 °C | 30 °F | Temperature unit |
| `0` | Quantity equal to zero | Status code 0 defined as "normal" | Field type and code meaning table |
| `200` | HTTP success response code | A 200 ms time threshold | Event type and field name |

For temperature, **30 °C** and **30 °F** are two different physical states; 30 °F corresponds to approximately **−1.11 °C**. If a program keeps only `30` and discards the unit, the true temperature value cannot be reliably recovered from the stored number.

### 3.2. Syntax, Semantics, and Pragmatics

Three related questions can be distinguished:

- **Syntax:** does the representation conform to the expected structure? For example, is a string valid JSON?
- **Semantics:** what do the fields and values mean? For example, `latency_ms` is latency in milliseconds and `http_status` is an HTTP status code.
- **Pragmatics (context-dependent use):** given a specific goal and policy, what conclusion or action should be taken? For example, alerting when latency exceeds a service's threshold.

A JSON string can be **syntactically valid** yet **semantically invalid**:

```json
{
  "latency_ms": -350,
  "http_status": 999
}
```

The JSON above can be parsed, but negative latency does not match the standard definition of response time, and 999 lies outside the standard HTTP status code range (100–599). Therefore, the system must validate **value bounds**, not just syntax.

### 3.3. "Correct Value" Does Not Yet Mean "Correct Conclusion"

Suppose an API call receives HTTP 200. We can conclude **the server returned status 200**. However, from that data alone, we cannot conclude:

- The user received the result they needed.
- All downstream dependencies are healthy.
- The system had low latency all day.
- There are no business errors hidden in the response body.

The meaning of a code must be bounded by **what it actually verifies**. Data can be accurate while a conclusion that goes beyond its scope is still wrong.

## 4. What Does Interpretive Context Include?

Context is the set of conditions indicating **who** recorded the data, **when**, **where**, **by what rules**, and **for what purpose**. Not every system needs to store every factor; what is necessary depends on the question that must be answered.

| Context Component | Question to Clarify | Error If Missing |
| --- | --- | --- |
| **Units and scales** | ms or s, °C or °F, score out of 10 or 100? | Comparing wrong orders of magnitude or thresholds |
| **Type and schema** | What type is the field, is it required, how does it relate to other fields? | Misreading strings as numbers or misassigning values |
| **Source and collection method** | Is the data from a sensor, manual input, file, API, or computation? | Trusting unverified data or data measured by a different method |
| **Timestamp and time zone** | What point in time does the data reflect, and is it still fresh? | Drawing conclusions from stale state, missing deadlines |
| **Code definitions and version** | What do codes 1/0 or statuses mean under which rule version? | Rules changed while old logic is still applied |
| **Scope and granularity** | One event, one user, one hour, or the whole system? | Overgeneralizing from a single observation |
| **Evaluation goal and threshold** | Are we checking validity, speed, or availability? What is the threshold? | Arbitrary "pass"/"fail" judgments |
| **Access rights and security** | Who is permitted to view or use the value? | Correct interpretation, but exposing data to unauthorized parties |

### 4.1. Time: Same Instant, Two Displays

```text
2026-11-29T09:00:00Z
2026-11-29T16:00:00+07:00
```

The two strings above refer to **the exact same instant in time**. The `Z` notation denotes UTC, while `+07:00` is an offset of seven hours ahead of UTC. If only `"09:00"` is stored without a date and time zone, a program cannot uniquely determine the actual point in time. For submission deadlines, event trigger times, transaction histories, or system logs, that omission can produce wrong results.

### 4.2. Number Formats Depend on Locale Conventions

The string `"1,234"` can be understood as **one thousand two hundred thirty-four** where commas separate thousands, or **one point two three four** where a comma is the decimal separator. Consequently, input from CSV files, forms, or foreign systems needs explicit **format parsing rules**. One should not guess values simply by stripping all dots or commas.

For currency, both the **currency unit** and the **rounding method** can change the outcome. Payment logic should not merge values like `100 USD` and `100 VND` into the same bare number `100`.

### 4.3. Missing Data Is Different from Zero

Consider a product quantity table:

| Recorded Value | Possible Interpretation |
| --- | --- |
| `0` | Measured and confirmed quantity is 0 |
| `null` | No value for this field in JSON representation; insufficient to know why |
| Field completely absent | The source did not send the field; possibly due to schema version or an error |
| `""` | Empty string; usually invalid for a quantity field without a conversion rule |
| `"N/A"` | Convention denoting "not applicable" if defined; otherwise just a string |

**Missing**, **not applicable**, **unmeasured**, and **equal to 0** are distinct states. Automatically replacing every missing value with 0 can distort inventory, revenue, or operational metrics.

## 5. Running Example: Turning an API Record into a Conditional Conclusion

Let us analyze the problem: **"Did a service call exceed the allowed latency threshold?"**

Illustrative specification:

- Each record belongs to **one** request to a service; it includes service name, route, latency, HTTP status, and timestamp.
- `latency_ms` is a non-negative integer, measured in milliseconds.
- `http_status` is an integer from 100 to 599. Codes in the range 200–299 are classified as **2xx**.
- `observed_at` must be an ISO 8601 timestamp with time zone information.
- The latency threshold is **supplied by the caller**, in ms; **exceeding the threshold** means `latency_ms > nguong_ms`, while **equal to the threshold** has not exceeded it.

We intentionally keep the threshold as a parameter instead of hardcoding it inside the function: if a service has a different policy, the analysis logic remains reusable. This illustrates the distinction between **observed data**, **interpretation rules**, and **evaluation results**.

### 5.1. Separating Inputs, Rules, and Outputs

| Component | Content |
| --- | --- |
| **Input from record** | `service`, `route`, `latency_ms`, `http_status`, `observed_at` |
| **Contextual input** | `nguong_ms` and the definition of "exceeding the threshold" |
| **Validation** | Correct types, non-negative latency, HTTP code within range, timestamp with time zone |
| **Processing rules** | `thuoc_nhom_2xx = 200 <= http_status < 300`; `cham = latency_ms > nguong_ms` |
| **Output** | Service info, normalized timestamp, and two separate evaluations: 2xx group, latency threshold exceeded |

### 5.2. Reference Implementation in Python

```python
from datetime import datetime, timezone


def phan_tich_yc(ban_ghi: dict, nguong_ms: int) -> dict:
    """Interpret an HTTP record against the supplied threshold."""
    if type(nguong_ms) is not int or nguong_ms < 0:
        raise ValueError("nguong_ms must be a non-negative integer")
    if not isinstance(ban_ghi, dict):
        raise TypeError("ban_ghi must be a dict")

    for truong in (
        "service", "route", "latency_ms",
        "http_status", "observed_at",
    ):
        if truong not in ban_ghi:
            raise ValueError(f"Missing required field: {truong}")

    for truong in ("service", "route"):
        gia_tri = ban_ghi[truong]
        if not isinstance(gia_tri, str) or not gia_tri.strip():
            raise ValueError(f"{truong} must be a non-empty string")

    do_tre = ban_ghi["latency_ms"]
    ma_http = ban_ghi["http_status"]
    if type(do_tre) is not int or do_tre < 0:
        raise ValueError("latency_ms must be a non-negative integer")
    if type(ma_http) is not int or not 100 <= ma_http <= 599:
        raise ValueError("http_status must be an integer 100–599")

    chuoi_gio = ban_ghi["observed_at"]
    if not isinstance(chuoi_gio, str):
        raise ValueError("observed_at must be an ISO 8601 string")
    try:
        thoi_diem = datetime.fromisoformat(
            chuoi_gio.replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise ValueError("Invalid observed_at format") from exc
    if thoi_diem.tzinfo is None or thoi_diem.utcoffset() is None:
        raise ValueError("observed_at must include a time zone")

    return {
        "service": ban_ghi["service"],
        "route": ban_ghi["route"],
        "observed_at_utc": thoi_diem.astimezone(
            timezone.utc
        ).isoformat(),
        "thuoc_nhom_http_2xx": 200 <= ma_http < 300,
        "vuot_nguong_do_tre": do_tre > nguong_ms,
        "do_tre_ms": do_tre,
        "nguong_ms": nguong_ms,
    }


su_kien = {
    "service": "catalog-api",
    "route": "/tim-kiem",
    "latency_ms": 350,
    "http_status": 200,
    "observed_at": "2026-11-29T09:00:00Z",
}

ket_qua = phan_tich_yc(su_kien, nguong_ms=300)
print(ket_qua["thuoc_nhom_http_2xx"])  # True
print(ket_qua["vuot_nguong_do_tre"])  # True

ket_qua_khac = phan_tich_yc(su_kien, nguong_ms=500)
print(ket_qua_khac["vuot_nguong_do_tre"])  # False
```

The function clearly expresses **which inputs come from measurement**, **which input is the evaluation rule**, and **which results are derived**. With the same record, changing `nguong_ms` from 300 to 500 flips the "exceeded threshold" conclusion from true to false. That does not mean the 350 ms measurement changed.

Checking `type(x) is int` rejects both `True` and `False` for fields requiring integers; in Python, `bool` is a subclass of `int`. The function also distinguishes invalid records from valid-but-slow ones. For real production use, an HTTP/JSON ingestion layer may add a normalization step before calling this function, such as converting duration from seconds to milliseconds using an agreed exact rule.

**Limits to keep in mind:** `thuoc_nhom_http_2xx = True` only states that the response code belongs to the 2xx class; it does not by itself prove that the user's business operation succeeded. `vuot_nguong_do_tre = True` only states that **one observation** exceeded **one threshold**; it does not prove that the entire service is unavailable.

### 5.3. Why Not Conclude System Health from a Single Record?

Suppose the operations team defines: "Alert when the **95th percentile latency (p95)** over a five-minute window exceeds 300 ms, with a minimum sample count per monitoring policy." This problem is completely different from checking the latency of **one request**.

To compute p95 according to policy, one must collect an **eligible set of records**, define the time window, handle error/missing records, and choose a percentile computation method. Then the **unit of analysis** shifts from a single event to a group of events. One slow request can exist in a system while p95 remains low; conversely, many slow requests can push p95 above the threshold.

Conclusions must be accompanied by **data scope**. This is why we must separate an **observed event** from an **aggregated metric** and a **policy-based evaluation**.

## 6. Data Quality and Reliability of Information

A accurately decoded value does not necessarily reflect reality. Measured data can be wrong due to sensors, unsynchronized clocks, logging errors, manual entry, lost records, or inappropriate collection methods.

### Aspects to Check

| Aspect | Verification Question | Example |
| --- | --- | --- |
| **Accuracy** | Does the value accurately reflect the object/event? | Does the timer include queue wait time as defined by "latency"? |
| **Completeness** | Are all necessary fields and records present? | Are logs dropped when the server is overloaded? |
| **Consistency** | Do sources and fields contradict one another? | One source records ms while another records s without conversion |
| **Timeliness** | Is the data still relevant at decision time? | This morning's inventory count may no longer be accurate this afternoon |
| **Provenance** | Who/what generated the data, when, and by what method? | Logs recorded by a proxy differ from timings measured in the browser |
| **Representativeness** | Does the measured sample reflect the population we want to reason about? | Measuring only one network region yet drawing global conclusions |

Sometimes "processed" data is even less reliable than the original raw data, for instance a summary table that lost a filter condition or applied the wrong time zone. **Processing does not automatically turn data into truth.**

### 6.1. Distinguishing Events, Inferences, and Decisions

A workflow can be divided into three layers:

1. **Observation:** "Request R took 350 ms."
2. **Conditional inference:** "350 ms exceeds the 300 ms threshold of configuration A."
3. **Decision:** "Flag this call for investigation" or "open an alert when additional aggregate conditions are met."

Moving from step 1 to step 2 requires **rules**. Moving from step 2 to step 3 requires an **action policy**. One should not collapse all three into a statement like "the service is broken" if the supporting conditions are not met.

### 6.2. Missing Data Is Not Proof of a State

For example, if the system receives no monitoring records for one minute, it could be because:

- The service genuinely had no requests.
- The logger crashed or lost connectivity.
- The log-shipping pipeline is delayed.
- A filter dropped part of the data.

One cannot reliably infer "no errors" from "no logs seen." When missing data affects decisions, the output should include states such as **"insufficient data"** or **"unknown"**, rather than silently assigning a success value.

## 7. From Data to Programs: Schemas, APIs, and Databases

A **data contract** specifies what the data producer and data consumer agree upon. It typically includes:

- Field names, types, requiredness, units, and valid value sets.
- Meanings of codes and rules for handling `null`, empty strings, or absent fields.
- Time zones, date/time formats, and measurement precision.
- Provenance, schema version, and assumptions when combining multiple sources.
- Error rules and how to respond when data violates the contract.

### 7.1. Example Contract for an API Telemetry Event

| Field | Example Type | Meaning | Minimum Constraints |
| --- | --- | --- | --- |
| `service` | String | Service generating the event | Non-empty |
| `route` | String | Recorded route path | Non-empty |
| `latency_ms` | Integer | Request latency in milliseconds | 0 or greater |
| `http_status` | Integer | HTTP response code | From 100 to 599 |
| `observed_at` | String ISO 8601 | Observation timestamp, with time zone | Parseable into a definite instant |

The contract above **does not yet specify every detail** of the latency measurement. When two services share a `latency_ms` field, it must still be clarified whether it is measured at the client, proxy, or server, and whether connection setup time is included. If definitions differ, comparing values directly can be misleading.

### 7.2. Programs Operate Across Multiple Layers

```mermaid
flowchart LR
    A["OS / network\nreceives bytes"] --> B["Decode JSON\nand validate schema"]
    B --> C["Normalize units\nand timestamps"]
    C --> D["Algorithms, logic\nand business rules"]
    D --> E["Information and\nconditional results"]
    E --> F["API / UI /\ndatabase"]
```

Different types of errors can occur at each layer:

- **Network/OS:** missing bytes, interrupted stream, unreadable file.
- **Representation:** string is not valid JSON or encoding mismatches.
- **Schema:** field has wrong type, is missing, or value is out of domain.
- **Semantics:** wrong unit or field name understood under a different definition.
- **Algorithm:** wrong formula or logical condition.
- **Business logic:** evaluation threshold no longer matches new policies.

Therefore, "the program ran without crashing" does not prove the conclusion is right. Correctness requires **correct bytes, correct structure, correct meaning, and correct rules in context**.

### 7.3. Databases Store Values, but Meaning Lives in the Design

In a database, naming a column `latency_ms` is already better than `value` because it clearly indicates the quantity and unit. However, **column names do not replace measurement documentation**, type/domain constraints, and access policies.

When adding aggregate metrics, avoid an ambiguous `avg` field. A field like `average_latency_ms_5m` helps readers recognize the unit and time window; one still needs to document the calculation method, source, and sampling conditions.

If a table is stored for later auditing, pay attention to **rule versioning**: an earlier 350 ms event might have been classified as "slow" under that day's 300 ms threshold, even though the current threshold has changed to 500 ms. Tracing conclusions requires knowing the threshold applied at evaluation time.

## 8. Information Is Not Identical to Bit Count or Data Length

In **information theory**, concepts like entropy focus on the uncertainty of a data source and its encoding/transmission capacity. They **do not automatically measure the business meaning** of a message.

For example, a single bit `0` or `1` can represent the "open/closed" state of a switch; in a safety-critical system, that value can have enormous consequences. A multi-megabyte log file can be of little use if it lacks timestamps, lacks field definitions, or contains erroneous data.

Therefore:

- **Representation size** indicates the storage/transmission resources required.
- **Probabilistic information content** relates to uncertainty and symbol generation patterns.
- **Meaning and practical value** depend on conventions, problem domain, reliability, and goals.

One should not assume "more bytes" means "better understanding" or "better decision-making."

## 9. Common Misconceptions

| Misconception | Why It Is Incorrect | How to Handle It |
| --- | --- | --- |
| "Having a number means having complete information" | A number lacks unit, subject, or scope | Attach schema, unit, and source |
| "Valid JSON means valid data" | JSON only verifies syntax, not semantics or reality | Validate types, domains, and rules |
| "HTTP 200 always means business success" | 2xx codes describe HTTP outcomes; business contracts need separate evaluation | Check body content, rules, and functional outcomes |
| "No value means equal to 0" | Absence can mean unmeasured or collection failure | Distinguish missing, `null`, 0, and not applicable |
| "Same column name means same meaning" | Systems may measure at different points, units, and times | Standardize data definitions |
| "One slow record proves the whole system is slow" | A single sample does not represent the entire distribution | Define measurement window, sample size, and aggregate metrics |
| "A result true today is always true tomorrow" | Thresholds, configs, and states can change | Store timestamps, policy versions, and assumptions |

## 10. Guided Practice Exercises

### Exercise 1 — One Value, Four Layers

An attendance system records `{"student_id":"S12","status":1}`. Identify the **data**, **information**, **meaning**, and **context** needed to know whether student S12 is present or absent.

**Hint:** no firm conclusion can be drawn without the code table for `status`. You need to know whether 1 means "present", "absent", or "unconfirmed", as well as which class session and timestamp the event belongs to.

### Exercise 2 — Two Interpretations of the Same String

System A sends `"1,234"` and System B receives the data as a numeric value. Describe at least two ways to parse the string, potential errors, and how to design the data contract to avoid errors.

**Hint:** standardize the thousands and decimal separators. When exchanging between systems, you can use valid JSON numbers with a dot decimal separator and no grouping separators, while explicitly stating the unit if it is money or a measured quantity.

### Exercise 3 — Enough Data to Compare?

Two services report latencies `350` and `0.2`. Can you conclude which service is faster? What if you know the first value is 350 ms and the second is 0.2 seconds?

**Hint:** after normalization, `0.2` seconds equals **200 ms**, which is less than 350 ms. However, to conclude "service B is faster in general", you must also know whether the two numbers were measured the same way, over the same scope, and represent multiple calls.

### Exercise 4 — Spotting Over-Inference

A report states: "Today there was an HTTP 500 request, so the entire system went down." What is wrong with this statement? Rewrite the conclusion to match the evidence.

**Hint:** you can confirm that **one request** received an HTTP 500 response, indicating a server-side error in that case. To conclude a full outage, you need additional metrics on scope, duration, error rate, and service reachability.

### Exercise 5 — Changing Threshold While Keeping Data Constant

Based on the event in Section 5, evaluate with three thresholds: **200 ms, 350 ms, and 500 ms**. State the `vuot_nguong_do_tre` result under the rule `latency_ms > nguong_ms`.

**Reference answer:** with 350 ms observed, the results are **True, False, False** respectively. The **equal to threshold** case does not exceed it, because the specified operator is `>` rather than `>=`.

### Exercise 6 — Designing a Schema for Inventory

A system needs to answer "is product X in stock?". Propose the minimum required fields and explain why `so_luong = 0` differs from `so_luong = null`. Then add the requirement "reserved stock cannot be sold" and identify the new context needed.

**Hint:** at minimum you need product ID, available quantity, and inventory snapshot timestamp. When reservations exist, you may need reserved quantity, reservation status, and concurrency update rules; total warehouse stock alone is insufficient to determine sellable quantity.

## 11. Checklist for Designing Data and Interpreting Results

Before writing algorithms or drawing conclusions from a data source, ask yourself:

1. **Representation:** is this bytes, a string, a number, or an identifier? What is the encoding convention?
2. **Structure:** have field names, types, relationships, and value domains been defined?
3. **Semantics:** what quantity or state does the value express, under which unit and code table?
4. **Context:** who recorded it, when was it measured, by what method, and within what scope?
5. **Quality:** is the data missing, wrong, stale, biased, or unrepresentative?
6. **Interpretation rules:** which algorithm, threshold, policy, and version are being applied?
7. **Limits of conclusions:** what does the information allow us to assert, and what is it insufficient to assert?
8. **Verifiability:** can a conclusion be traced back to the original record and the rules used?

**Key takeaway:** data is the representation of values or events; information is what can be learned from data when placed into structure and processing; meaning tells us how values and results are understood; and context determines which interpretation fits and bounds the conclusions. In computer science, a trustworthy result requires **correct representation, correct semantics, sufficient context, and correct processing rules**.
