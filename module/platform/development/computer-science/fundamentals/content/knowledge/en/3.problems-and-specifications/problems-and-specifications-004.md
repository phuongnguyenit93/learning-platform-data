# Functional, Resource, Time, and Execution Environment Constraints

A computer science problem does not only ask to "find an answer." The solution must also **obey business rules**, **stay within resource limits**, **meet required speed or deadlines**, and **run in the real environment**. The same algorithm may be a fine choice on a personal computer yet unsuitable on a memory-constrained device; a program producing the right answer after 30 seconds may fail the needs of an online service.

In computer science, identifying constraints is the bridge connecting **problem statements**, **verifiable specifications**, **algorithm/data-structure selection**, and **practical program design**. This lesson distinguishes four groups of constraints and presents how to write, analyze, test, and resolve conflicts among them.

## 1. From Problem Statement to Verifiable Specification

Consider the requirement: "Build a class enrollment feature for students, fast and error-free when many people access it."

This statement indicates direction but is insufficient for programming and testing. What does "enroll" mean if the class is full? Are duplicate enrollments allowed? How many milliseconds is "fast"? How many requests per second is "many people"? Which server does it run on, and is there a database?

A **specification** clarifies:

- **Inputs:** Data, format, value domains, size, and data sources.
- **Outputs:** Results, status codes, system state changes, and permitted side effects.
- **Conditions and invariants:** What must be true before, during, or after processing.
- **Limits:** Allocated resources, allowed time, and supported environment.
- **Acceptance methods:** Test cases or measurements showing whether requirements are met.

Succinctly:

> **Problem = inputs + outputs + correctness rules + constraints + acceptance criteria.**

A specification does not need to be a long document. An algorithmic problem may only need a few lines defining input size, output, time limit, and memory limit. A multi-user service may need API contracts, data rules, load models, deployment environments, and error-handling plans.

### 1.1. Four Main Constraint Categories

| Category | Answers the question | Concrete example | Typical verification method |
| --- | --- | --- | --- |
| **Functional** | What must the system do and what must never be violated? | Do not record two enrollments for the same student in the same class; do not exceed seat capacity | Input/output tests, data invariants, concurrency tests |
| **Resource** | How much CPU, RAM, storage, connections, bandwidth may be consumed? | An application process uses at most 512 MiB of RAM | Measure resources under specified load, boundary testing, monitoring |
| **Time** | By when or how fast must it finish or respond, under what load? | 95% of enrollment requests respond within 250 ms at 100 requests/second | Measure latency, throughput, deadlines, and error rate |
| **Execution environment** | Under what hardware, software, network, permission, and data conditions must it run? | Linux x86-64, Python 3.12, PostgreSQL 16, private network between app and DB | Compatibility tests, deploy and run on target environment |

These categories are **closely interrelated**. RAM limits affect data structures; latency limits affect query strategies; the DBMS affects how concurrent transactions are guaranteed. Categorizing helps reasoning and task division, though one requirement can span multiple views. For instance, "do not lose confirmed enrollments when the server restarts" is both a functional persistence correctness requirement and dependent on storage mechanisms and operating environment.

### 1.2. Distinguishing Requirements, Constraints, Assumptions, and Goals

- **Requirement:** Something needed to solve the problem, such as "allow cancelling enrollment before the deadline."
- **Constraint:** A limiting or mandatory condition when solving, such as "do not exceed 60 seats" or "use at most 512 MiB of RAM." A requirement can also be phrased as a constraint.
- **Assumption:** Something temporarily treated as true, such as "every request comes from an authenticated user." Assumptions must be documented and confirmed; if false, the solution may become invalid.
- **Optimization goal:** Something we want to improve, such as "reduce operating cost" or "reduce average latency." Optimization goals may have to yield to mandatory constraints.

Do not replace acceptance conditions with vague adjectives like "fast", "stable", "lightweight", or "cross-platform." They must be made concrete with units, scope, data, and measurement methods.

## 2. Functional Constraints: Defining What Counts as Correct

**Functional constraints** describe permitted behavior, expected outputs, and conditions the system must not violate. They usually originate from business rules, data structures, and component communication contracts.

For the class enrollment feature, we must specify at minimum:

1. Each class has an identifier and a non-negative integer capacity.
2. Each student has a valid identifier and may enroll at most once per class.
3. No new enrollments are accepted once the class is full.
4. A valid enrollment increases active enrollment count by exactly one.
5. Invalid or rejected requests do not alter enrollment state.
6. Concurrent requests must be processed so that the rules above still hold.
7. The system returns status codes clear enough for callers to know whether enrollment succeeded, was already enrolled, was full, or had invalid data.

### 2.1. Preconditions, Postconditions, and Invariants

To describe precisely, let:

- \(C\): capacity of a class, a non-negative integer.
- \(S\): set of student IDs currently enrolled in that class.
- \(x\): student ID submitting an enrollment request.
- \(S'\): set of IDs after the request completes.

A **precondition** is what must hold when applying a defined operation—for example, the class exists, the class ID is valid, and the requester is authenticated and permitted to enroll. When input fails preconditions, the contract must specify the response; do not let the program produce undefined states.

An **invariant** is what must always remain true at observable points under the transaction model:

\[
0 \leq |S| \leq C.
\]

Because \(S\) is a set, a student ID cannot appear twice in the *model*. When implementing with a database table, a corresponding unique constraint is needed; merely writing "data is a set" in documentation does not prevent duplicate records on its own.

**Postconditions** describe the state after the operation:

- If \(x\notin S\) and \(|S|<C\), outcome is **ENROLLED**, with \(S'=S\cup\{x\}\).
- If \(x\in S\), outcome is **ALREADY_ENROLLED**, with \(S'=S\).
- If \(x\notin S\) and \(|S|=C\), outcome is **FULL**, with \(S'=S\).
- If the request is invalid or unauthorized, outcome is the corresponding error, with \(S'=S\).

An important detail is check ordering: authentication and authorization must be processed before leaking sensitive information; "already enrolled" may be checked before "class full" if the contract specifies repeated requests return **ALREADY_ENROLLED**. The example sets above assume only active enrollments; if waitlisted, cancelled, or transferred statuses exist, further specification is required.

### 2.2. Easily Overlooked Edge Cases

| Case | Question the specification must answer |
| --- | --- |
| Capacity equals 0 | Should new enrollments always be rejected? |
| Class has exactly one seat left | Who gets it under two concurrent requests? |
| Student resends request due to network drop | Does it create an extra record or increment count twice? |
| Student ID has lowercase, spaces, or unusual Unicode | Rejected or normalized by which rule? |
| Class is deleted during enrollment | How are the response and transaction state handled? |
| Request fails after partial write | Can it be rolled back, and is the return result accurate? |
| Unauthorized user | Is class info or student list leaked? |

These scenarios make clear that functional specifications must address **inputs, state, errors, and concurrency**, not just a single success scenario.

### 2.3. Modeling with a Pure Function Before Addressing Storage

To study and verify core rules, we can write a Python function that does not mutate the input set:

~~~python
import re

def decide_enrollment(
    student_id: str,
    enrolled_ids: set[str],
    capacity: int,
) -> str:
    """Only decides status; does not persist data."""
    if capacity < 0:
        raise ValueError("Capacity must be non-negative")

    if not isinstance(student_id, str) or not re.fullmatch(
        r"SV[0-9]{6}", student_id
    ):
        return "INVALID_ID"

    if student_id in enrolled_ids:
        return "ALREADY_ENROLLED"

    if len(enrolled_ids) >= capacity:
        return "FULL"

    return "CAN_ENROLL"


members = {"SV000001", "SV000002"}

assert decide_enrollment("SV000003", members, 3) == "CAN_ENROLL"
assert decide_enrollment("SV000002", members, 3) == "ALREADY_ENROLLED"
assert decide_enrollment("SV000003", members, 2) == "FULL"
assert decide_enrollment("abc", members, 3) == "INVALID_ID"
assert members == {"SV000001", "SV000002"}  # Data not modified.
~~~

Here, the `SV` prefix and six ASCII digits are **an illustrative input assumption**. Real organization IDs may follow other rules. The function also **performs no authentication, writes no DB records, and provides no safety when two requests run concurrently**. It captures only the decision logic testable in isolation. This helps separate the functional model from the complete program.

## 3. Resource Constraints: Limiting Compute and Storage Costs

A logically correct solution can still fail if it demands more resources than the environment allows. Common resource types include:

| Resource | Measurable unit / metric | Example constraint |
| --- | --- | --- |
| Main memory (RAM) | MiB, GiB, peak memory per process | Processing process does not exceed 512 MiB RAM |
| CPU | Cores/vCPUs, CPU time, utilization | One vCPU allocated for the application process |
| Storage | Bytes, record count, I/O rate | Temporary files stored at most 2 GiB total |
| Network | Transfer volume, throughput, connection count, packet limits | Each request has payload at most 1 MiB |
| Connections and concurrency | DB connection count, threads, processes, queues | DB connection pool has at most 20 connections |
| External services | API call rate limits, quota | At most 50 API calls/second |

Not every resource uses the same units. **MB** is usually understood as \(10^6\) bytes, whereas **MiB** equals \(2^{20}\) bytes; write explicit units to avoid discrepancies. "Max 512 MiB RAM" also needs to state whether it applies to one process, one container, or the whole system, and by which metric it is measured.

### 3.1. Analyzing Complexity Before Measuring in Practice

In computer science, we commonly use:

- **Time complexity** \(T(n)\): amount of computational work as a function of input size \(n\).
- **Space complexity** \(M(n)\): auxiliary memory or total memory, depending on analysis convention; must be stated explicitly.
- **Big-O:** A way to describe an upper bound on growth rate with \(n\), typically dropping constants and slower-growing terms at large scale.

For example, finding an ID in an unsorted array usually requires \(O(n)\) comparisons in the worst case. If we build a hash-table-backed set, constructing the set typically has \(O(n)\) expected cost and uses \(O(n)\) auxiliary memory; each membership check is typically \(O(1)\) on average, though this must not be treated as an absolute guarantee in every case.

If we perform \(q\) lookups on the same data, a simple cost model is:

\[
T_{\text{scan}}(n,q)=O(qn), \qquad
T_{\text{hash}}(n,q)=O(n+q)\ \text{average}.
\]

For small \(q\), building an extra structure may not pay off. For large \(q\), trading more RAM to reduce search work is often sensible. This is an example of **resource constraints interacting with algorithm choice**.

### 3.2. Complexity Does Not Replace Measurement

Two algorithms that are both \(O(n)\) can still differ dramatically in constant factors, memory access patterns, cache effects, and function-call overhead. A program handling 100,000 elements cannot take "100,000 × raw data size" as its final RAM estimate if each element also carries metadata, pointers, hash-table overhead, and allocator overhead.

A sensible process:

1. Estimate current input size and projected growth.
2. Analyze \(T(n)\), \(M(n)\), and resources of each component.
3. Measure on representative data: both typical cases and large/adverse cases.
4. Monitor **peak usage**, not just averages; e.g., RAM spiking when loading an entire file into memory.
5. Leave safety headroom for runtime, libraries, connections, OS, and load fluctuations.

**Data import example:** If allocated 256 MiB of RAM while a CSV file can be 1 GiB long, reading the entire file before processing risks exceeding the limit. Reading line-by-line or in batches reduces auxiliary memory, provided the processing algorithm supports it. However, if all data must be sorted, external sort, temporary files, and multiple I/O passes may be needed; disk capacity and time then become constraints too.

### 3.3. Contended Resources

On a server, one process may share CPU, disk, and network with other processes. Increasing thread count does not always increase throughput: synchronization locks, resource contention, bounded DB connections, and context switching can slow the system down.

With the class enrollment app, a limit of 20 DB connections is a constraint to factor into a 100 requests/second goal. If each transaction holds a connection too long, queues will grow even while application CPU sits idle. Solutions must examine resources **across the entire path**, not just one code snippet.

## 4. Time Constraints: When and How Fast?

"Time" in a specification can refer to several distinct concepts. Distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| Algorithm runtime | Computational work, typically described by \(T(n)\) | Scanning a list \(O(n)\) |
| Latency | Time from receiving a request to producing a result at the chosen measurement point | API request completes within 250 ms |
| Throughput | Number of requests or data volume completed per unit time | 100 requests/second |
| Deadline | Time by which work must finish relative to a specified event or timestamp | Control response within 20 ms |
| Timeout | Maximum wait duration before treating an operation as timed out | Stop waiting on external service after 2 seconds |
| Business deadline | Timestamp defined by system policy | Close enrollment at 23:59 in a specified time zone |

**Complexity** and **latency** are not synonymous. \(O(n\log n)\) does not tell you exact milliseconds; real latency also includes queuing, OS scheduling, memory access, disk, network, dependent services, and system load.

### 4.1. Writing Measurable Time Goals

"The API must be fast" is insufficient. A specification can state:

> In a 10-minute load test at 100 enrollment requests/second with a representative dataset, **at least 95% of requests complete within 250 ms** measured at the API gateway from full request receipt to full response transmission; system-error response rate does not exceed 0.1%.

This example still needs details on load mix, ratios of successful/duplicate/full enrollments, environment setup, and measurement method. The numbers here are **hypothetical illustrative targets**, not universal benchmarks for every service.

Why use percentiles? If 99 requests take 50 ms and one takes 10 seconds, the average can hide poor experience for some users. The **p95** percentile is the threshold at or below which roughly 95% of observations fall, per the chosen percentile method. **p99** highlights tail latency further but requires enough samples to measure stably. Specify whether measurement occurs at client or server and whether queuing time is included.

### 4.2. Soft Deadlines and Hard Deadlines

- **Soft deadline:** Missing the deadline degrades service quality without necessarily rendering the result completely worthless; e.g., a search page responding slowly.
- **Hard deadline:** Missing the deadline is considered a system-requirement failure; common in certain real-time control systems.

A hard deadline requires analyzing **worst-case execution time**, schedulability, interrupts, and an environment supporting timing guarantees. You cannot measure average runtime on a laptop and conclude a hard deadline is met. General-purpose operating systems, network operations, and cloud services have unpredictable variance; strict real-time needs require appropriate architecture and verification.

### 4.3. Timeouts, Retries, and Duplication

If an app sends an enrollment request and times out, that **does not prove** the transaction failed. The server may have recorded the enrollment while the response was lost on the network. Unconditional retries can produce duplicate or erroneous outcomes if the service is not designed to handle repeats.

Thus, a specification can require an **idempotency key** or equivalent mechanism to recognize retries of the same operation. The server must store and check keys consistently, rather than relying solely on the client remembering state. On the other hand, unbounded automatic retries can overload the system; cap retry counts, backoff intervals, and eligible retry conditions.

### 4.4. Allocating a Per-Component Time Budget

Suppose the server-side response goal is 250 ms. It can be broken down as:

~~~text
Receive, authenticate, and authorize   25 ms
Wait for connection / queue            35 ms
DB queries and transaction            120 ms
Business logic processing              20 ms
Build and send response                20 ms
Safety margin                          30 ms
--------------------------------------------
Total budget                          250 ms
~~~

This is an **illustrative allocation for investigation and design**, not a real-world guarantee. Steps can overlap, vary, and do not necessarily sum cleanly across percentiles. Measure end-to-end latency under specified load. If a DB query routinely exceeds its budget, algorithms, indexes, transactions, and infrastructure configuration all need review.

## 5. Execution Environment Constraints: Where Does It Run and What Does It Depend On?

The **execution environment** is the set of conditions a program depends on to operate correctly. A program can pass all tests on a developer machine yet fail after deployment due to differences in OS, library versions, data types, permissions, or network characteristics.

### 5.1. Layers of the Environment

| Layer | What to describe | Common bugs if omitted |
| --- | --- | --- |
| Hardware / architecture | CPU, x86-64/ARM64, memory, specialized devices | Machine-code dependencies or unsupported instructions |
| Operating system | Linux/Windows, version, processes, filesystem, permissions | Broken paths; case sensitivity mismatches; insufficient write permissions |
| Runtime and tools | Python/JVM/Node, version, package libraries | Changed APIs; incompatible dependencies |
| Database | DBMS, version, schema, indexes, transactions, collation | Different query behavior; encoding bugs; race conditions |
| Network and protocols | DNS, TLS, proxy, firewall, ports, timeouts | Connection failures, certificate errors, blocked external services |
| Deployment configuration | Environment variables, secrets, service addresses, deployment region | Connecting to wrong target, leaking secrets, missing parameters |
| Data / locale | UTF-8, Unicode normalization, locale, timezone, units | Wrong string comparisons, wrong timestamps, decimal bugs |
| Platform limits | Container, memory, startup policy, filesystem | Process killed, no persistent disk, slow startup |

For example, two files **Student.csv** and **student.csv** may be treated by the filesystem as distinct names or identical depending on the environment. Software should not rely on unconfirmed filename rules. Likewise, a timestamp "April 1 at 00:00" without a time zone can break enrollment deadlines when users and servers sit in different regions.

### 5.2. Example Environment Contract

For the illustrative class enrollment service:

~~~text
Application server OS: Linux x86-64
Runtime: Python 3.12
Database: PostgreSQL 16
Text encoding: UTF-8
Stored timestamps: UTC; display timezone per user
App - DB connectivity: inside controlled network
Permissions: application account has only required DB privileges
Resources: 1 vCPU and max 512 MiB RAM per application instance
Persistence: enrollment data resides in DB, not relying on instance RAM
~~~

These versions and specs are just an **example of a hypothetical target environment**. When building a real product, specify the platform the organization actually provides. Also distinguish **development**, **testing**, and **production** environments; "works on my machine" does not mean it meets the target environment.

### 5.3. Hidden Dependencies to Control

- **Clocks:** Use timezone-aware timestamps for business milestones; consider monotonic clocks for measuring elapsed intervals; do not assume clocks across machines stay perfectly synchronized.
- **Storage:** Data in RAM or ephemeral container storage can be lost when a process/instance restarts; durability needs an appropriate solution.
- **Encoding and comparison:** Unicode has multiple representations for visually identical characters; normalization and comparison rules must align with business requirements.
- **Concurrency:** Two independent processes do not share an in-memory lock; preserving system-wide invariants requires synchronization suited to where state is stored.
- **Security:** Assuming "servers on the internal network are trusted" can leave authentication and authorization missing. Trust boundaries must be defined.
- **Compatibility:** Pin library versions or define supported version ranges and test compatibility on upgrades.

## 6. A Complete Specification: Class Enrollment Service

After categorizing constraints, we can write a concise specification with verifiable items.

### 6.1. Description and Scope

**Purpose:** Allow authenticated students to enroll in an open class, show clear results, and keep active enrollments within seat capacity.

**In scope:** Submitting enrollment requests, checking status, and preventing duplicate enrollments within a class.

**Out of scope for this example:** Payments, waitlists, tuition, student priority, and batch multi-class enrollment. Leaving items out of scope does not mean they are unimportant; they need their own specifications if present in a real system.

### 6.2. Requirements Table with Acceptance Criteria

| ID | Category | Requirement statement | Acceptance criterion |
| --- | --- | --- | --- |
| F-01 | Functional | Valid student can enroll in an open class when seats remain | Returns **ENROLLED**, exactly one active enrollment record exists |
| F-02 | Functional | Each (class_id, student_id) pair has at most one active enrollment | Test repeated and concurrent requests; no duplicate records appear |
| F-03 | Functional | Active enrollment count does not exceed capacity | With one seat remaining, two concurrent requests do not overbook |
| F-04 | Functional | Input errors or lack of permission write no data | Returns appropriate error code; before/after state matches |
| R-01 | Resource | Each app instance uses at most 512 MiB RAM | Monitor peak RAM during load test and specified boundary tests |
| R-02 | Resource | Each instance holds at most 20 DB connections | Measure open connections throughout test |
| T-01 | Time | API p95 latency at most 250 ms at 100 requests/second | 10-minute load test on described environment and data; confirm measurement |
| T-02 | Time | Slow requests have a defined timeout mechanism | Test unresponsive DB scenario; no inconsistent state recorded |
| E-01 | Environment | Deployed on Linux x86-64 and Python 3.12 | Run integration tests and start service in target environment |
| E-02 | Environment | Data persists in PostgreSQL 16 | After restarting app instance, confirmed data remains retrievable |

Values in this table are a **sample requirement set** chosen to illustrate specification writing. For acceptance in a real project, finalize request-type ratios, database size, DB configuration, counted error rates, measurement points, RAM profiling method, and concurrent load generation.

### 6.3. Request and Response Contract

Example application message:

~~~json
{
  "class_id": "CS101-A",
  "student_id": "SV000123",
  "request_id": "req-8c42d"
}
~~~

Illustrative success result:

~~~json
{
  "status": "ENROLLED",
  "class_id": "CS101-A",
  "student_id": "SV000123"
}
~~~

The contract must define how business statuses map to HTTP codes (if using HTTP), which fields are required, authentication, traceability, and retry rules for the same **request_id**. Never implicitly assume **student_id** in the body proves the sender is authorized to act for that ID; the server must establish identity from a trusted authentication mechanism.

### 6.4. Preserving Invariants Under Concurrent Enrollment

The simple logic below is **insufficient** under two concurrent requests:

~~~text
If remaining seats > 0:
    Insert one enrollment record
~~~

Two processes can both observe "one seat left" and both insert an enrollment. This is a **race condition**: checking logic looks right in isolation, yet the whole system violates the invariant.

An implementation strategy can use a **database transaction**:

~~~text
BEGIN TRANSACTION

1. Verify access permissions at the appropriate layer.
2. Lock the target class record within the transaction scope.
3. Check for duplicate enrollment backed by a unique key.
4. If already enrolled: return consistent result, do not increment seats.
5. If full: reject, write no changes.
6. If seats remain: create enrollment and update occupied seat count.
7. COMMIT all related changes.

If an error occurs: ROLLBACK and return appropriate status.
~~~

Detailed design must also specify transaction isolation level, DB constraints, lock ordering, retry behavior, and idempotency. If every write path for the same class locks and updates the same record under a consistent protocol, transactions serialize at the critical point. A DB unique constraint protects against bugs or alternate write paths. Do not rely solely on a lock inside one app instance, since multiple instances may exist.

### 6.5. Linking Requirements to Verification

A **traceability** table helps ensure no constraint is forgotten:

~~~text
F-03 (do not exceed capacity)
    -> Invariant |S| <= C
    -> Synchronized transaction + DB constraint
    -> Concurrency test on a class with 1 seat left
    -> Inspect data after all requests finish

T-01 (p95 <= 250 ms at 100 req/s)
    -> End-to-end API latency at specified measurement point
    -> DB design, connection pool, and load control
    -> 10-minute load test, representative dataset
    -> Report percentiles, throughput, and errors

E-02 (persisted in DB)
    -> Independent of instance RAM
    -> Persist and commit transaction
    -> Restart instance, query enrollments
    -> Compare results before/after restart
~~~

**Passing functional acceptance does not replace load testing**, and passing a load test does not prove functional correctness. Every constraint needs corresponding evidence; sometimes one test serves multiple requirements.

## 7. Constraints Change Algorithm and Data Structure Choices

The optimal solution depends on constraints, not just on statements like "find", "sort", or "count."

| Problem | Changing condition | Potentially reasonable choice | Trade-off to check |
| --- | --- | --- | --- |
| Check ID existence | Few lookups, small data | List scan | No extra structure needed |
| Check ID existence | Very frequent lookups, RAM available | In-memory set / hash table | Extra memory; needs consistent updates |
| Lookup ID in DB | Large data, many requests | Appropriate keys / indexes | Consumes storage, increases write cost |
| Process large file | RAM smaller than file size | Streaming or chunked reading | Operations needing global data can be harder |
| Sort huge data | Does not fit in RAM | External sort | Costs I/O, temp files, and time |
| Low-latency API response | Queries multiple dependent services | Cache or alter query path when suitable | Stale data, consistency, refresh cost |
| Enroll bounded seats | High concurrency | Transactions and concurrency control | Lock contention, queuing, throughput |

For example, a hash table has \(O(1)\) average membership lookup, yet does not automatically satisfy "at most 512 MiB." An in-memory set of IDs can also drift across multiple instances; if data represents business state needing durability and synchronization, a DB or shared state store with proper consistency is necessary.

Technical choices must therefore rest on **operation model, size, resources, concurrency, correctness, and environment**, rather than ranking solely by a single Big-O notation.

## 8. Handling Conflicts Between Constraints

Constraints can compete directly. For example:

- Lower latency may use more caching, requiring RAM and consistency mechanisms.
- Saving RAM may use streaming, requiring multiple read passes and extra I/O for some operations.
- Reliable writes may need transactions or synchronous storage, increasing latency.
- Running across multiple runtime versions may limit features or add compatibility tests.
- Handling high load may add app instances, demanding careful concurrency and shared-state design.

When encountering conflicts, proceed in order:

1. **Separate mandatory requirements from optimization goals:** Not losing data may outweigh shaving a few milliseconds.
2. **Clarify limits:** Does "max 512 MiB RAM" apply per instance or system-wide? Is "250 ms" p95 or every request?
3. **Estimate and measure:** Analyze complexity, build a small prototype, benchmark with representative data and config.
4. **Propose options with quantified trade-offs:** E.g., Option A saves RAM but increases I/O; Option B is faster but needs more resources.
5. **Agree on formal adjustments when impossible:** If two limits cannot be met simultaneously, report exact figures and request a controlled spec change; never silently drop a limit.
6. **Re-test all affected conditions:** A speed optimization can break consistency or fail when out of memory.

### 8.1. Example of a Problem with Infeasible Limits

Suppose a requirement asks to "read 5 GiB of data from a storage drive with 100 MiB/s maximum throughput and return the complete result in 1 second", while forcing all 5 GiB to be read through that drive. Ideal data transfer alone requires at least roughly:

\[
\frac{5\times 1024\ \text{MiB}}{100\ \text{MiB/s}}
= 51.2\ \text{seconds}.
\]

Under those assumptions, a 1-second target is infeasible; code optimization cannot overcome the I/O lower bound. Changing the conclusion requires changing an assumption or design—such as preprocessing/indexing, pre-warming a cache, reading only needed subsets, or using higher-throughput infrastructure. This is why specifications must quantify both inputs and resource limits.

## 9. Method for Gathering and Writing Constraints Before Coding

### Step 1 — Identify the Problem and Users

State who uses it, what they want to accomplish, where data comes from, and what counts as a correct outcome. Separate mandatory features from nice-to-haves.

### Step 2 — Record Data Domains and Edge Cases

Lock in types, formats, maximum element counts, duplicate possibilities, empty inputs, wrong types, anomalous data, and state-update rules. If time or currency is involved, specify time zones and units.

### Step 3 — Write Correctness Rules

Use concrete examples, decision tables, preconditions, postconditions, and invariants. For critical business rules, examine concurrency, retries, and partial failures.

### Step 4 — Quantify Resource and Time Budgets

Specify memory, CPU, storage, network, connection limits, throughput, latency, deadlines, and worst-case execution time if needed. Clarify whether limits apply per process, container, machine, or whole service.

### Step 5 — Frame the Execution Environment

List OS, CPU architecture, runtime, libraries, DB, network, configuration, permissions, and storage mechanism. Specify corresponding test environments. Distinguish **mandatory** conditions from **assumptions awaiting confirmation**.

### Step 6 — Choose Model/Algorithm and Verify

Compare data structures and complexity at projected scale; test with representative data. Run functional tests, measure resources/latency, and check compatibility on the target environment. Record remaining undefined assumptions and limits.

### 9.1. Reusable Specification Template

~~~text
Problem name:
Goal / users:
In scope / out of scope:

Inputs:
- Types, formats, value domains:
- Data volume / rate:
- Empty / invalid / duplicate cases:

Outputs:
- Expected results:
- Status / errors and side effects:

Functional constraints:
- Preconditions:
- Postconditions:
- Invariants:
- Concurrency / retry / partial failure:

Resource constraints:
- RAM / CPU / storage / network / connections:
- Scope level and measurement method:

Time constraints:
- Latency / throughput / deadline / timeout:
- Load model, measurement duration, percentile:

Execution environment:
- OS / architecture / runtime / DB / protocols:
- Config, permissions, encoding, timezone:

Assumptions to confirm:
Acceptance criteria and verification tests:
Open trade-offs or risks:
~~~

The decisive point is that **every statement must be answerable by observation, testing, or logical proof**. "The system must be stable" must turn into concrete measurements; "must not exceed capacity" must be verified even when multiple requests arrive simultaneously.

## 10. Common Mistakes When Specifying Constraints

**1. Describing only the happy path.** If a spec says only "enroll succeeds when seats remain", implementers can miss invalid data, duplicate requests, full classes, missing permissions, and concurrent requests.

**2. Using ambiguous units.** "Max 500 MB" does not tell whether MB or MiB is meant, nor process RAM vs. server RAM. "Process under 2 seconds" also lacks start/end points and load conditions.

**3. Deducing performance solely from Big-O.** Big-O describes growth trends, omitting constants, memory, network, disk, and real input distributions.

**4. Measuring on a non-representative environment.** A high-RAM laptop or empty DB does not reflect a 512 MiB server with a populated DB, limited connections, and concurrent load.

**5. Confusing timeouts with failed transactions.** A caller timing out does not mean the server failed to persist data. If retries lack duplicate-request recognition, state can duplicate or become inconsistent.

**6. Locking data only in one process's memory.** When an application has multiple instances, independent locks do not coordinate. Global invariants must be protected at the shared state store or via an appropriate synchronization protocol.

**7. Treating assumptions as verified facts.** "All student IDs are valid", "the network is always up", or "the database is never slow" are dangerous assumptions without checks and failure handling.

**8. Turning goals into unmeasurable absolutes.** "Never error" or "run as fast as possible" are hard to verify; replace with clear conditions, quantitative targets, and behavior when limits are exceeded.

## 11. Guided Practice Exercises

### Exercise 1 — Classify and Clarify

Given these statements:

A. Each account may hold at most three active login sessions.

B. Process memory does not exceed 128 MiB.

C. With 1,000 concurrent users searching, 99% of queries finish within 1 second.

D. The program must run on an ARM64 Linux device and must not write to the read-only filesystem.

E. If the product code does not exist, the API returns a deterministic error code and creates no order.

**Suggested answers:** A and E are functional constraints; B is a resource constraint; C is a time constraint (with load condition); D is an execution environment constraint. Specifically, D also constrains storage resource usage. For C, add load generation method, data size, measurement point, and test duration to form a full acceptance criterion.

### Exercise 2 — Choosing an Algorithm Under Limits

A system needs to check existence of an ID among \(n=1,000,000\) IDs, with \(q=2,000,000\) lookups. Two options:

- Option A: linear scan of the whole list each time, worst-case \(O(n)\) per lookup.
- Option B: build a hash table in \(O(n)\) average, then \(O(1)\) average per lookup, requiring extra memory.

**Question:** Which option tends to fit if RAM is sufficient? What if RAM is too small to hold the hash table?

**Hint:** With many lookups, B tends to reduce total cost from \(O(nq)\) to \(O(n+q)\) average. However, RAM limits can make B infeasible; in that case consider sorted data, on-disk indexes, batched lookups, or another storage solution. Do not decide by Big-O alone without measurements and data characteristics.

### Exercise 3 — Finding Gaps in a Specification

Initial spec: "If the class has seats, add the student to the list and return success."

**Add at least five cases that need clarification.**

**Hint:** Invalid ID, unauthorized user, duplicate enrollment, class filling up under two concurrent requests, write failure, timeout followed by retry, closed class, zero-capacity class. Each case should have a result code and post-operation data state rules.

### Exercise 4 — Analyzing Physical Limits

A program must process an entire 2 GiB dataset stored on disk. The disk's maximum sequential read rate is 200 MiB/s; assume all data must be read from that disk. Ideally, how much time at minimum does data transfer alone take?

\[
\frac{2\times1024}{200}=10.24\text{ seconds}.
\]

**Note:** If the spec requires finishing in 5 seconds, optimizing CPU algorithms alone is insufficient. Re-examine the "must read everything" assumption, change storage/access layout, or renegotiate the limit. This figure is an ideal lower bound for reading, excluding processing and other overhead.

### Exercise 5 — Writing a Short Specification

Specify a "upload profile picture" feature with these conditions: only the account owner may change the photo; maximum size 5 MiB; request acknowledgement responds within 2 seconds under specified network conditions; stored on a system allowing service restarts without losing photos.

Clarify: allowed formats, checking file content rather than just file extension, handling oversized files, memory limits during processing, when "saved" is returned, durable storage setup, read/write permissions, the 2-second measurement point, and testing after restart. This exercise forces combining all four constraint groups.

## 12. Summary of Core Knowledge

When facing a software requirement or algorithmic problem, ask in order:

1. **What is right?** Define inputs, outputs, functional rules, invariants, and error cases.
2. **How much may be used?** Define RAM, CPU, storage, network, and shared resources.
3. **How fast or by when?** Define latency, throughput, deadlines, timeouts, load conditions, and measurement methods.
4. **Under what conditions must it run?** Define hardware, OS, runtime, database, network, permissions, encoding, and configuration.
5. **Where does the evidence come from?** Link each constraint to functional tests, algorithm analysis, performance measurements, or environment tests.

**A good specification clearly separates solutions that satisfy requirements from those that do not.** From computational thinking and logic, learners express correctness conditions; from algorithms and data structures, learners estimate costs; from operating systems, networks, and databases, learners understand limits when programs enter production. Writing all four constraint groups clearly before implementation reduces requirement disputes, guides sound solution selection, and builds the basis for systematic verification.
