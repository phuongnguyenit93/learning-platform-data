# Choosing Structures for Event Calendars, Prefix Suggestions, and Time Queries

An event calendar application typically must support several distinct query types: looking up an event by ID, listing events within a time window, finding currently ongoing events, retrieving the next starting event, and suggesting calendar titles or locations as the user types the first few characters. No single data structure is optimal for all of these operations.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, structure selection relies on invariants, operations, and time and memory costs. This lesson uses a calendar system as a case study combining hash tables, time-ordered indexes, interval trees, heaps, and tries. The goal is to understand which queries each structure serves, which fields must be indexed, and the costs incurred when an event is added, updated, or deleted.

## 1. Define the Data and Questions to Answer

An event record may include:

| Field | Meaning |
|---|---|
| `event_id` | Unique identifier of the event |
| `calendar_id` | Calendar or group owning the event |
| `title` | Event title |
| `start_time` | Start timestamp |
| `end_time` | End timestamp |
| `timezone_id` | Time zone used for display and calendar interpretation |
| `location` | Location, if any |
| `version` | Version or update sequence number |

We assume events have non-empty durations, with the invariant:

\[
start\_time < end\_time.
\]

To prevent boundary-touching events from counting as overlapping, this lesson uses half-open intervals:

\[
[start\_time,end\_time).
\]

This means an event includes its start instant and excludes its end instant. Two events `[09:00, 10:00)` and `[10:00, 11:00)` do not overlap.

Before selecting indexes, distinguish the queries:

1. Find an event by `event_id`.
2. List events whose `start_time` lies in `[from, to)`.
3. List events having any overlap with `[from, to)`.
4. Find events ongoing at instant `t`.
5. Find the next event starting at or after the current time.
6. Suggest titles, calendars, or locations starting with a user-entered prefix.

Queries 2 and 3 look similar yet have different conditions. An event starting before `from` can still extend into the query interval. This difference determines whether an interval index is needed or a `start_time` index suffices.

## 2. Two Time Query Types That Must Not Be Confused

### 2.1. Events Starting Within an Interval

For query interval \([a,b)\), the condition is:

\[
a \le start\_time < b.
\]

If data is sorted by `start_time`, we locate the first entry with `start_time` not less than `a` via `lower_bound`, then read forward until `start_time` reaches `b`. With N events and K results:

\[
O(\log N + K).
\]

This query is favorable for a sorted array, balanced search tree, or B+ tree keyed by time.

### 2.2. Events Intersecting the Query Interval

An event \([s,e)\) intersects \([a,b)\) if and only if:

\[
s < b \quad\text{and}\quad e > a.
\]

For instance, querying `[10:00, 12:00)` must return `[09:30, 10:30)` even though it started before 10:00. An index keyed by `start_time` can find events with `s < b`, yet if many old events ended before `a`, we still have to filter them out after reading.

To efficiently find overlapping intervals, an **interval tree** can be used. One implementation is a balanced search tree keyed by `(start_time, event_id)` augmented with `max_end` for each subtree:

\[
max\_end(x)=\max(end(x),max\_end(left),max\_end(right)).
\]

If a subtree's `max_end` is no greater than `a`, no interval in that subtree can intersect `[a,b)`, so the entire branch can be skipped. If a node's `start_time` is already at least `b`, the node and its right subtree in `start_time` order cannot intersect the query.

Augmenting with `max_end` prunes many irrelevant branches. The number of visited nodes depends on interval distribution and result count; do not assume every augmented tree variant guarantees `O(log N + K)` for all reporting queries. Choose an interval tree variant with suitable guarantees, or measure visited nodes on real workloads.

### 2.3. Events Ongoing at an Instant

At instant `t`, an event is ongoing when:

\[
start\_time \le t < end\_time.
\]

This is a stabbing query on a set of intervals. An interval tree can find intervals containing `t` while pruning subtrees whose `max_end` does not exceed `t` or whose `start_time` lies after `t`.

If the application only needs the next event to start, the condition differs: find the smallest `start_time` not less than `now`. A heap or an ordered index on `start_time` is a better fit.

## 3. Hash Table: Looking Up Events by ID

A hash table maps `event_id` to the event record:

\[
event\_id \longrightarrow Event.
\]

Lookup, insertion, and deletion typically take O(1) expected cost with a good hash function and controlled load factor. Hash tables suit:

- Opening a detail page when a user selects an event.
- Validating `event_id` on update or deletion.
- Reading the current record before updating secondary indexes.

A hash table does not preserve chronological order. It is unsuitable for listing events in a time window or prefix-matching titles.

A management layer can store primary records in a hash table:

~~~cpp
#include <string>
#include <unordered_map>

struct Event {
    std::string id;
    std::string title;
    long long start;
    long long end;
};

std::unordered_map<std::string, Event> events_by_id;
~~~

This is only the ID lookup store. For time queries, secondary indexes are needed; avoid scanning the entire hash table every time a user changes dates on the calendar if event counts are large.

## 4. Time-Ordered Index

### 4.1. Sorted Array

If the calendar changes infrequently or is batch-loaded, you can store a vector of `(start_time, event_id)` pairs sorted by:

\[
(start\_time,event\_id).
\]

Querying events starting in `[a,b)` uses `lower_bound` to find `a` and iterates until `b`, costing `O(log N + K)`. Traversing the entire calendar chronologically costs `O(N)` and utilizes contiguous memory well.

The weakness is that middle inserts or deletes require shifting elements, costing `O(N)`. For minor updates, this can be acceptable; for continuous updates, a balanced tree or B+ tree usually fits better.

### 4.2. Balanced Search Tree

A balanced tree stores keys ordered by `(start_time,event_id)`. It supports bound lookups, inserts, deletes, and ordered traversal in `O(log N)` for search/update and `O(N)` for full traversal. Queries starting in `[a,b)` typically cost `O(log N + K)`.

Balanced trees fit when data changes frequently and ordering is required. They add pointers and balancing metadata per node; locality is usually worse than vectors because nodes can be scattered in memory.

### 4.3. B+ Tree for Large Datasets

If data exceeds RAM and resides on SSD or disk, a B+ tree packs many keys per page. The index can use a composite key:

\[
(calendar\_id,start\_time,event\_id).
\]

When querying by calendar and start interval, the system locates the first leaf page and reads consecutive leaf pages sequentially. Approximate I/O cost is:

\[
O(\log_F N + K/B),
\]

where `F` is the branching factor and `B` is index entries or records per page. This estimate assumes result data resides inside leaf pages or has good locality; if the index points to scattered records, fetching actual records can incur extra I/O.

## 5. Heap: Finding the Next Event to Start

If the application frequently retrieves the event with the smallest `start_time`, a min-heap is a natural choice. Each parent has a key no greater than its children; the smallest element sits at the root.

- Build a heap from N elements via bottom-up heapify: O(N).
- Peek at the upcoming event: O(1) to read the root.
- Pop the upcoming event: O(log N).
- Insert an event: O(log N).

A heap does not support fast arbitrary lookup or deletion by `event_id` without an auxiliary position index. A calendar may cancel an event before its start time; with only a plain heap, **lazy deletion** can be used:

1. Each event has a current version or status in the ID hash table.
2. When modifying or canceling, update the primary record and increment the version.
3. Push the new version into the heap if needed.
4. When popping from the root, cross-check ID and version against the hash table. If canceled or stale, discard it and pop the next element.

This approach is simple, though stale entries can accumulate in the heap. Periodically purge the heap or use an indexed heap if arbitrary updates/cancellations happen frequently.

## 6. Trie: Prefix Suggestions

Prefix queries differ from time queries. If a user types “họp”, the application wants titles starting with “họp”, such as “Họp nhóm”, “Họp dự án”, or “Họp phụ huynh”.

A **trie** is a character tree. Each edge represents a character or character unit; the path from root to a node represents a prefix. Nodes can mark word endings or store suggestion lists.

With a prefix of length L and K results, walking to the prefix node takes O(L). Retrieving results depends on how suggestion lists are stored at nodes:

- If traversing the entire subtree, cost depends on visited nodes and result count.
- If each node pre-stores top K suggestions, queries can be faster, at the trade-off that updating a title may require updating metadata along the path from leaf back to root.
- If using a priority queue to select top K by ranking score, there is also traversal and selection cost.

Tries can use significant memory because each node stores multiple branches or child tables. A compressed trie (radix tree) merges single-child paths to reduce node count.

### 6.1. Sorted Dictionary Array

If titles change infrequently, a vector of normalized, lexicographically sorted strings also supports prefix queries:

1. Use `lower_bound` to find the first string not less than `prefix`.
2. Scan subsequent strings while they still start with `prefix`.
3. Stop as soon as the prefix no longer matches.

Locating the position costs O(log N), followed by checking matching strings and emitting K results. This approach typically saves memory over a trie and enjoys good locality, though inserting/deleting strings in the middle of a vector can cost O(N).

### 6.2. Why Hash Tables Cannot Replace Tries

A hash table is great for looking up full keys like “Họp dự án A”. However, the prefix “Họp” is not a complete key. Finding all strings starting with a prefix in a hash table generally requires scanning all stored keys, costing O(N) expected in the number of stored strings.

If the product needs live suggestions as the user types character by character, a trie or sorted array fits better. If only exact lookup is needed after the user finishes typing, a hash table can suffice.

### 6.3. Vietnamese and Unicode Normalization

Do not treat UTF-8 strings as byte arrays where each byte corresponds to one character. A Vietnamese character can span multiple bytes; visually identical text can also have different Unicode composed/decomposed forms.

Before indexing prefixes, define:

- Unicode normalization, typically NFC or a unified canonical form.
- Case-insensitivity policy.
- Whether Vietnamese diacritics are distinguished. If accent-insensitive search is permitted, maintain a secondary normalized key or generate search variants; do not silently strip accents if doing so introduces ambiguity.
- Whether prefixes are measured in Unicode characters or bytes. Interfaces should slice along valid character boundaries.

For example, searching “hop” can be defined as accent-insensitive matching for titles like “Họp nhóm”. This is a product and data-normalization decision, not an automatic property of a trie.

## 7. Coordinating Multiple Indexes in a Calendar System

A realistic architecture can maintain multiple indexes serving different queries:

| Index | Key | Purpose |
|---|---|---|
| Primary hash table | `event_id` | Open, edit, or delete events by ID |
| Time index | `(calendar_id, start_time, event_id)` | List events starting in an interval and scan by calendar |
| Interval tree | `(start_time, event_id)`, with `max_end` | Find events intersecting an interval or containing an instant |
| Min-heap | `start_time, event_id, version` | Retrieve the next event to start |
| Trie or sorted dictionary | normalized `title` | Prefix title suggestions |

Implementing all five indexes is not mandatory. Each index adds memory, build cost, and update cost. Add a structure only when its query group is important enough to justify that cost.

### 7.1. Adding or Editing an Event

When an event changes time or title, all affected indexes must be updated. A logical workflow:

1. Look up the old record by `event_id`.
2. Determine old keys in the time index, interval tree, heap, and trie.
3. Delete or invalidate old entries.
4. Validate `start_time < end_time` and normalize the title.
5. Update the primary record and insert new keys into the indexes.
6. Publish changes within a transaction or consistent synchronization mechanism.

Updating only the primary hash table while forgetting the time index can leave users seeing the event on the old date. Updating indexes first and failing to write the primary record can leave indexes pointing to non-existent data.

In a database, use a transaction to update the record and related indexes atomically. In memory, use a shared mutex protecting related state or a well-designed snapshot/versioning mechanism. Lazy deletion in a heap is an intentional exception: stale items remain temporarily yet must be validated before use.

### 7.2. Deleting an Event

Deletion must handle all secondary representations:

- Delete the record from the hash table.
- Delete time and interval keys.
- Mark stale heap items invalid or delete them using an indexed heap.
- Remove the title from the trie/dictionary, updating top-K suggestions if cached.

If deletions may be retried after network errors, operations should be idempotent: deleting an `event_id` that no longer exists must not corrupt indexes or mistakenly delete a newer version.

## 8. Batch Queries and Batch Processing

When a user loads a weekly calendar, the system may need multiple consecutive day queries. Executing each day as an independent query can repeat searches and read the same pages.

If queries are consecutive or non-overlapping intervals, you can:

1. Sort queries by start time.
2. Scan events once in `start_time` order.
3. Distribute events to matching intervals using a sweep line or two pointers.

For overlapping interval queries, maintain an active event set: add events as `start_time` enters the window and remove them once `end_time` no longer intersects the query. A min-heap keyed by `end_time` can quickly evict finished events; another structure tracks currently active events to emit results.

For multiple prefix suggestions, prefixes can be sorted and traversed in the trie or dictionary as a group to reuse shared path segments. If multiple prefixes share “họp”, starting from the root for every single prefix is unnecessary.

Batching helps when query counts are large enough and responses can be deferred slightly. If the UI requires instant feedback after every keystroke, per-query latency and debouncing may matter more than peak throughput.

## 9. Time Zones, Recurring Events, and Time Boundaries

Time data follows its own rules. An event created for 09:00 local time should not be interpreted merely as the string `"09:00"`, because time zones and daylight saving transitions can shift the underlying UTC instant.

A design typically stores:

- Start/end times converted into canonical instants, such as UTC timestamps.
- The IANA time zone of the calendar or event to render local times accurately.
- Recurrence rules (if any) along with exceptions and per-instance overrides.

For weekly recurring events, generating infinite future instances ahead of time is unnecessary. You can store the recurrence rule and expand occurrences within a query window. Time indexes then generally cover materialized occurrences within a finite window, or use a dedicated query layer for recurrence rules.

Always explicitly define query intervals as `[from,to)`, handle equal timestamps, events spanning midnight, and boundary-touching events. If using integer timestamps at second or millisecond precision, keep precision uniform across the entire system.

## 10. Example Selection by Requirements

Suppose an application manages 500,000 events with 8,000 creates/edits/deletes per day. Users commonly:

- Open events by ID.
- View weekly or monthly calendars.
- Find all events ongoing at a given time.
- Receive title suggestions while typing.
- View the next upcoming event.

A sensible design could be:

- Hash table keyed by `event_id` for open and update operations.
- B+ tree keyed by `(calendar_id,start_time,event_id)` if data lives in a database and needs ordered weekly/monthly queries.
- Interval tree if overlap or ongoing-event queries are high-frequency and large-scale.
- Min-heap if a worker continuously pops the next upcoming event; if multiple workers or frequent cancellations exist, consider a keyed priority queue or indexed heap.
- Trie for prefix suggestions when titles update frequently; sorted dictionary if titles rarely change and memory savings matter.

If the system holds only a few thousand events in RAM, a vector sorted by `start_time` plus an ID hash table may be simpler and fast enough. Add specialized interval trees, tries, or heaps only when measurements show the corresponding queries are bottlenecks.

| Primary Need | Compact Choice | When Additional Structures Are Needed |
|---|---|---|
| Lookup by ID | Hash map | Add an ordered index when chronological traversal is needed |
| Starts within interval | Sorted vector, balanced tree, or B+ tree | Choose B+ tree when data is large or on disk |
| Overlapping time intervals | Interval tree | When `start_time` index scans too many old events |
| Next upcoming event | Min-heap | Indexed heap when arbitrary deletions/updates are frequent |
| Prefix suggestions | Trie or sorted dictionary | Trie when updates are fast and prefix responses are frequent |

## 11. Takeaways

An event calendar combines multiple query types and thus often benefits from multiple specialized indexes. Hash maps look up records by ID; arrays/trees/B+ trees keyed by `start_time` serve starts-in-interval queries; interval trees serve overlap queries; min-heaps retrieve the next upcoming event; tries or sorted dictionaries serve prefix suggestions.

Distinguish “starts in interval” from “intersects interval”: the latter must examine `end_time` as well. Standardize half-open intervals, time zones, and recurring-event rules. When updating or deleting an event, synchronize all secondary indexes under a single transaction or consistent protocol.

Do not add every possible structure upfront. Measure the workload, pick indexes serving critical queries, account for update and memory costs, and optimize from empirical data.
