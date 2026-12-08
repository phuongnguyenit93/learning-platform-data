# Interval Partitioning for Overlapping Time Intervals

**Interval partitioning** (also known as *minimum meeting rooms*) is a **greedy** problem: given multiple meetings or jobs, each occupying a time interval, assign them to the **fewest rooms** such that no two overlapping jobs share a room.

An efficient solution avoids testing all room assignments. We **sort intervals by start time**, and maintain a **priority queue (min-heap)** ordered by the **finish time of the latest job in each room**. For a new interval, if the room finishing earliest is already free, reuse that room; if even that room is not yet free, open a new room. The strategy runs in **\(O(n\log n)\)** time and yields the **minimum number of rooms** under the assumption that each job requires one room and cannot be interrupted mid-execution.

It is essential to define **overlap** accurately, because two meetings finishing/starting at the exact same timestamp may or may not share a room depending on the model; we must then prove why the greedy decision is always optimal.

## 1. Problem Statement and Interval Convention

Given \(n\) jobs \(I_i\), each with start time \(s_i\) and finish time \(e_i\). In this lesson, we use **half-open intervals**:

\[
I_i=[s_i,e_i),\qquad s_i<e_i.
\]

That means a job **occupies the room at its start time**, but **does not occupy the room at its finish time**. Two intervals \([a,b)\) and \([c,d)\) overlap when:

\[
\max(a,c)<\min(b,d).
\]

Hence \([9,11)\) and \([11,13)\) **do not overlap**: the first job ends right when the second begins. They can share a room if no cleanup/transition time is required.

A **valid room assignment** maps each job to a room ID, ensuring that for any two jobs sharing a room, their intervals are disjoint. The **objective** is to minimize the number of distinct rooms used, not total room duration or total idle hours.

Example of six meetings:

| Job | Start | End | Half-open interval |
|---|---:|---:|---|
| A | 9 | 11 | [9,11) |
| B | 10 | 12 | [10,12) |
| C | 11 | 13 | [11,13) |
| D | 10 | 11 | [10,11) |
| E | 13 | 14 | [13,14) |
| F | 12 | 15 | [12,15) |

At timestamp 10, three jobs **A, B, D** run simultaneously. Since one room cannot host two jobs at once, **at least three rooms are mandatory**. The greedy algorithm will assign all six jobs using only three rooms.

### Distinguishing Related Problems

- **Select maximum non-overlapping meetings in one room** (*interval scheduling*): one fixed room, dropping jobs is allowed, goal is the largest number of accepted jobs. The typical greedy rule is **pick earliest finish**.
- **Assign all jobs to the fewest rooms** (*interval partitioning*): dropping jobs is not allowed; goal is the **minimum number of rooms**. Here the rule is **process jobs by start time and reuse the earliest-available room**.
- **Fixed \(R\) rooms and maximize accepted jobs**: rejecting or prioritizing jobs is allowed; requires a different optimization model.
- **Rooms with different capacities, equipment, or locations**: no longer the pure "identical rooms" problem; the basic algorithm may not fit.

Do not conflate problems merely because all of them involve time intervals.

## 2. Maximum Overlap Is a Lower Bound on Room Count

At any time \(t\), define:

\[
active(t)=|\{i\mid s_i\le t<e_i\}|.
\]

This is the number of jobs **occupying a room** at that moment. Let:

\[
\omega=\max_t active(t)
\]

be the **maximum overlap** (also called the *depth* of the interval set).

At a moment when \(\omega\) jobs run simultaneously, no two of them can be placed in the same room. Thus every valid plan needs at least \(\omega\) rooms:

\[
OPT\ge\omega.
\]

For example, at \(t=10\), A=[9,11), B=[10,12), D=[10,11) are all active, so \(\omega\ge3\). We can construct a plan using three rooms, implying \(\omega=OPT=3\) for the example.

**This lower bound proves optimality**: if the greedy algorithm uses at most \(\omega\) rooms, no algorithm can use fewer, so greedy is optimal. The goal is not merely producing a conflict-free schedule, but matching the lower bound given by concurrent jobs.

## 3. Greedy Idea: Earliest-Free Room Considered First

Sort jobs by **start time ascending**. When jobs share the same start time, ties can be broken by finish time and original index for consistent room assignments; the **minimum room count does not depend** on how ties are broken among positive-length intervals.

Maintain a **min-heap** containing **one entry per created room**:

\[
(\text{end},\ \text{roomId}).
\]

This entry represents the **finish time of the most recent job assigned to that room**. The heap always exposes the room with the smallest finish time.

For a new job \([s,e)\):

1. If the heap has no rooms yet, create a new room.
2. If the room at the top of the heap has **end \(\le s\)**, this room became free before or right when the new job starts. Pop that room from the heap to reuse it.
3. If **end \(>s\)** at the top of the heap, **every existing room is still busy** at time s. We must create a new room.
4. Record the job in the chosen room, then push the new entry **(e, roomId)** onto the heap.

**Inspecting only the room with the smallest end suffices.** If even the earliest-finishing room has end > s, all other rooms have end no smaller and cannot take the new job either. Conversely, if any room is free, the heap's top room is guaranteed free. No full scan of rooms is needed.

**Heap structure note:** In this implementation, the heap holds **one entry for every created room**, including currently idle rooms. It is not a list of only currently running meetings. After a meeting ends, its room's entry remains in the heap with its old end; when reusing the room, we pop the old entry and push the new end. Consequently:

- Heap size always equals the **number of created rooms**.
- Each room appears exactly once in the heap.
- The top entry is the **earliest-available room**, not necessarily an ongoing meeting.

Do not arbitrarily delete all entries with end <= s and discard them: without storing idle rooms in another structure, you would lose their room IDs for reuse.

## 4. Pseudocode for Minimum Room Partitioning

~~~text
minRooms(intervals):
    verify every interval has start < end

    sort intervals by (start asc, end asc, originalIndex asc)
    heap = min-heap ordered by (lastEnd, roomId)
    nextRoomId = 0

    for each interval x in sorted order:
        if heap not empty AND heap.min.lastEnd <= x.start:
            roomId = heap.popMin().roomId
        else:
            nextRoomId++
            roomId = nextRoomId

        assign x to roomId
        heap.push((x.end, roomId))

    return (nextRoomId, job -> room assignments)
~~~

Room IDs 1,2,3,... are just **labels**. If multiple rooms are free simultaneously, any free room may be chosen; ordering the heap by (end, roomId) makes output reproducible without affecting the optimal room count.

If only the **number of rooms** is needed, storing the full assignment list in the output is unnecessary; however, finish times in the heap are still needed. When the exact room for each job must be returned, store **roomId** alongside end, not just the finish time.

### Why Not Assign Rooms in Input Order?

If the input is not sorted by start time, a job appearing later in the list could start **earlier** than already-processed jobs; comparing end against the next job's start would then fail to reflect chronological order. Sorting by start is essential to prove that rooms with end > s are serving jobs that truly overlap at time s.

## 5. Tracing Six Meetings

The input is ordered **A, B, C, D, E, F**, and after sorting by `start`, then `end`, then original position, we process:

\[
A(9,11),\ D(10,11),\ B(10,12),\
C(11,13),\ F(12,15),\ E(13,14).
\]

The heap after assigning each job, written `(end,room)` and ordered for readability:

| Step | Job | Decision | Heap after assignment | Room count |
|---:|---|---|---|---:|
| 1 | A [9,11) | Heap empty → create room **1** | (11,1) | 1 |
| 2 | D [10,11) | 11 > 10 → room 1 busy; create room **2** | (11,1), (11,2) | 2 |
| 3 | B [10,12) | 11 > 10 → both rooms busy; create room **3** | (11,1), (11,2), (12,3) | 3 |
| 4 | C [11,13) | 11 <= 11 → reuse room **1** | (11,2), (12,3), (13,1) | 3 |
| 5 | F [12,15) | 11 <= 12 → reuse room **2** | (12,3), (13,1), (15,2) | 3 |
| 6 | E [13,14) | 12 <= 13 → reuse room **3** | (13,1), (14,3), (15,2) | 3 |

Result in **original input order**:

| Job | Interval | Room |
|---|---|---:|
| A | [9,11) | 1 |
| B | [10,12) | 3 |
| C | [11,13) | 1 |
| D | [10,11) | 2 |
| E | [13,14) | 3 |
| F | [12,15) | 2 |

Room timelines:

- **Room 1:** A [9,11) → C [11,13). Two intervals touch at the boundary, no overlap.
- **Room 2:** D [10,11) → F [12,15). Gap [11,12).
- **Room 3:** B [10,12) → E [13,14). Gap [12,13).

No two jobs in the same room run concurrently. At t=10, three jobs A, B, D overlap; hence at least three rooms are required. The algorithm uses exactly three rooms and is therefore **optimal**, not merely "valid."

## 6. Invariant and Proof of Minimum Room Count

We need to prove **validity** and **optimality** of the greedy algorithm.

### 6.1. Invariant Before Processing the Next Job

After assigning some prefix of jobs sorted by start:

1. **Every processed job is assigned to exactly one room.**
2. **No two jobs in the same room overlap.**
3. **The heap contains exactly one entry (lastEnd, roomId) per created room**, where lastEnd is the finish time of the latest job assigned to that room.
4. **The number of created rooms is the minimum possible needed for the processed jobs**, proved via the lower bound below.

Initially there are no jobs or rooms, so the invariants hold.

When processing job \([s,e)\), every prior job has start time at most s. If a room has lastEnd <= s, the last job in that room has already ended under the half-open convention. Since jobs inside a room are assigned in start order, placing the new job in that room causes no overlap with prior jobs; validity invariants remain true.

If no room is free, open a new room; clearly the job cannot conflict with any other job in the fresh room.

### 6.2. Why Is Opening a New Room Truly Unavoidable?

Suppose before a new job starting at s, there are **r rooms**. The algorithm opens room r+1 only when **lastEnd > s at the heap's minimum entry**.

Because the heap is ordered by ascending end, this means **lastEnd > s for all r rooms**. The last job in each room started **no later than s** because we sorted the data by start. Combined with end > s, at timestamp s there is **one job actively running in each existing room**. The new job is also active at s because **s < e**.

Therefore, right at timestamp s there exist **r+1 mutually overlapping jobs**. No valid plan can place those r+1 jobs into only r rooms:

\[
OPT \ge r+1.
\]

Since the algorithm just created room r+1, increasing the room count is **unavoidable** for every solution. Whenever at least one room is free, the algorithm reuses it without increasing the room count. By induction, after processing all jobs, the number of rooms created is **minimum**.

This argument also shows the algorithm uses exactly:

\[
\boxed{\text{Minimum rooms}=\omega=\max_t active(t).}
\]

**This is the optimality proof of the greedy decision**: every time a new room is created, there is a witness set of overlapping jobs proving that room count is strictly necessary. No backtracking or schedule-swapping is needed.

### 6.3. Why Pick the Earliest-Finishing Room?

At a job starting at s:

- If the **earliest-finishing room** is still busy, every other room is also busy → must open a room.
- If that room is already free, assigning to it is guaranteed valid → no need to open a room.

Thus checking **one** minimum entry suffices to decide whether to increase the room count. We do not necessarily optimize **total idle time** or another secondary criterion; the algorithm only optimizes **room count** as specified. With extra constraints (equipment, priority, travel between rooms), picking the earliest-free room must be re-evaluated.

## 7. Java 17+: Partitioning and Returning Room IDs in Original Order

The Java example below implements the algorithm using `PriorityQueue`. Each `Booking` has `id`, `start`, and `end`; intervals follow **[start,end)** and **start < end**. Timestamps are represented as abstract integers (e.g., hours or minutes from a common epoch), not date strings requiring parsing.

We retain each job's **original index** so that after processing by start time, the room assignments can still be returned in the original input order. Breaking ties by start, end, and original index makes printed output **deterministic**. Each `AvailableAt` entry in the heap stores when the room becomes free and the room ID.

Create file **MeetingRoomsGreedy.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class MeetingRoomsGreedy {
    record Booking(String id, int start, int end) {}
    record Assignment(String id, int room) {}
    record Schedule(int roomCount, List<Assignment> assignments) {}

    // Original position is preserved for stable reporting.
    private record Indexed(int originalIndex, Booking booking) {}

    // One entry per room: end time of the latest booking in that room.
    private record AvailableAt(int end, int room) {}

    static Schedule allocate(List<Booking> bookings) {
        Objects.requireNonNull(bookings, "bookings");

        List<Indexed> sorted = new ArrayList<>();
        int originalIndex = 0;
        for (Booking booking : bookings) {
            Objects.requireNonNull(booking, "booking");
            Objects.requireNonNull(booking.id(), "booking id");
            if (booking.start() >= booking.end()) {
                throw new IllegalArgumentException(
                    "Require start < end for every booking"
                );
            }
            sorted.add(new Indexed(originalIndex++, booking));
        }

        sorted.sort(
            Comparator.comparingInt(
                (Indexed x) -> x.booking().start()
            ).thenComparingInt(x -> x.booking().end())
             .thenComparingInt(Indexed::originalIndex)
        );

        PriorityQueue<AvailableAt> rooms = new PriorityQueue<>(
            Comparator.comparingInt(AvailableAt::end)
                      .thenComparingInt(AvailableAt::room)
        );

        Assignment[] byOriginalOrder = new Assignment[sorted.size()];
        int nextRoomId = 0;

        for (Indexed item : sorted) {
            Booking booking = item.booking();
            int roomId;

            // Endpoints may touch because intervals are [start, end).
            if (!rooms.isEmpty()
                    && rooms.peek().end() <= booking.start()) {
                roomId = rooms.remove().room();
            } else {
                roomId = ++nextRoomId;
            }

            byOriginalOrder[item.originalIndex()] =
                new Assignment(booking.id(), roomId);
            rooms.add(new AvailableAt(booking.end(), roomId));
        }

        return new Schedule(
            nextRoomId,
            List.copyOf(Arrays.asList(byOriginalOrder))
        );
    }

    public static void main(String[] args) {
        List<Booking> bookings = List.of(
            new Booking("A", 9, 11),
            new Booking("B", 10, 12),
            new Booking("C", 11, 13),
            new Booking("D", 10, 11),
            new Booking("E", 13, 14),
            new Booking("F", 12, 15)
        );

        Schedule schedule = allocate(bookings);
        System.out.println("Rooms: " + schedule.roomCount());
        for (Assignment a : schedule.assignments()) {
            System.out.println(a.id() + " -> room " + a.room());
        }

        Schedule adjacent = allocate(List.of(
            new Booking("X", 1, 3),
            new Booking("Y", 3, 5)
        ));
        System.out.println("Adjacent: " + adjacent.roomCount());

        Schedule overlap = allocate(List.of(
            new Booking("P", 1, 5),
            new Booking("Q", 2, 6),
            new Booking("R", 3, 7)
        ));
        System.out.println("All overlapping: " + overlap.roomCount());
        System.out.println("Empty: " + allocate(List.of()).roomCount());
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac MeetingRoomsGreedy.java
java MeetingRoomsGreedy
~~~

**Stdout:**

~~~text
Rooms: 3
A -> room 1
B -> room 3
C -> room 1
D -> room 2
E -> room 3
F -> room 2
Adjacent: 1
All overlapping: 3
Empty: 0
~~~

### Code Explanation

- `Booking`, `Assignment`, `Schedule`, `Indexed`, and `AvailableAt` are Java 17 **records**. `Indexed` remembers input position, and `Assignment[]` records results at those positions.
- Copying into `ArrayList<Indexed>` before sorting avoids requiring the caller's list to have O(1) random access; it also avoids mutating the caller's list in place.
- `Comparator.comparingInt` and `thenComparingInt` avoid subtracting two timestamps (which can overflow `int` at large values). The heap prioritizes smallest `end` then smallest `room`.
- `rooms.peek()` checks the earliest-available room. If end <= start, `remove()` pops that single old room entry and `add()` inserts the new end. Otherwise, `nextRoomId` increments to create a room.
- **No need to purge all finished rooms.** The heap keeps one entry for **each allocated room**, even when currently idle, enabling reuse of its `roomId`.
- Output is constructed via `List.copyOf(Arrays.asList(byOriginalOrder))`, an unmodifiable result list. For n=0, empty arrays and empty lists are handled cleanly with `roomCount=0`.
- The algorithm does not print a chronological room schedule because the code intentionally returns **jobs in input order**. To display each room's schedule chronologically, group `Assignment`s by `roomId` and sort by `start`.
- `id` is only for display; to look up jobs unambiguously by label, the caller should supply unique labels. Duplicate labels **do not break** interval partitioning, though they make reporting harder to distinguish.

Specific room assignments depend on tie-breaking rules when multiple jobs share identical start and finish times. Concrete room IDs may vary if rules change, but the **minimum room count** must remain the same.

## 8. Time and Space Complexity

Let \(n\) be the number of jobs and \(R\) be the number of rooms actually created, with \(R\le n\).

**Costs:**

1. Copying jobs and original indices into a list: **O(n)**.
2. Sorting by start time, end time, and index: **O(n log n)** time.
3. For each job, peeking at the heap O(1), removing an entry O(log R) if reusing, and inserting an entry O(log R) (or O(1) when the heap has few items). Across all jobs: **O(n log R)** upper bound.
4. Recording n room assignments: **O(n)**.

Total upper bound:

\[
O(n\log n+n\log R)=O(n\log n)
\]

for \(n\ge2\). For n=0 or n=1, time is constant/linear in reading the input. If intervals **already arrive in ascending start order**, the sort cost can be skipped and the stream processed in **O(n log R)** time for room assignment, plus room-tracking space.

**Memory:**

- Heap stores one entry per created room: **O(R)**.
- Sorted list and assignment array/list in the Java code: **O(n)**.
- Total extra memory beyond input in the demo program: **O(n+R)=O(n)**. If returning the full assignment list is unnecessary and data arrives sorted by start, sequential processing takes **O(R)** working memory.

If only the **minimum room count** is required, one can also compute **maximum overlap** by sweeping sorted start/end events. However, event sweeping returns only the count, **not directly which room each job gets**. A heap with `roomId` solves counting and assigning simultaneously.

## 9. Boundary Touching, Closed Intervals, and Transition Time

This lesson's `end <= start` rule is **correct for half-open intervals [start,end)**. If the model uses **closed intervals [start,end]**, two jobs touching at timestamp t **still overlap**, because both occupy the room at t. Then reusing a room requires **end < start**. No single comparison operator fits every problem; choose the operator based on the finish-time specification.

| Convention | Do [9,11] and [11,13] overlap? | Reuse condition |
|---|---|---|
| **Half-open [s,e)** | No | **end <= nextStart** |
| Closed [s,e] | Yes, at t=11 | **end < nextStart** |
| Half-open, needing cleanup \(\delta>0\) after meeting | Reusable only if enough cleanup time | **end + \(\delta\) <= nextStart** |

If cleanup time \(\delta\) is added, room availability can be modeled as **end + \(\delta\)** instead of end; however, beware **integer overflow** when adding or use a wider time type. Jobs with different cleanup times require storing each job's specific ready timestamp per assignment.

For date-time string inputs, standardize **time zones**, formats, and epochs before comparing; lexicographic comparison of time strings like "9:00" and "10:00" can fail depending on format. The Java code uses `int` solely to focus on the algorithm; real applications can use `Instant`, `LocalDateTime` with time-zone rules, or minutes/seconds since a common epoch.

**Zero-length intervals:** If [s,s) is allowed under a set model, it is **empty** and occupies no room. The Java example **rejects** `start >= end` so every job has positive duration and the proof "opening a new room → one more job active at s" always holds. If a specification permits 0-duration jobs, handle them separately (e.g., consuming no room) rather than feeding them blindly into positive-interval logic.

## 10. Counting Rooms via Start/End Events

If **only the room count is needed, not specific assignments**, a *sweep line* works. Create events:

- A **start** event at `start`: increments the count of active jobs.
- An **end** event at `end`: decrements the count of active jobs.

Sort events ascending by timestamp. With **[start,end)** intervals, at the **same timestamp**, **end events must be processed before start events** so jobs that just ended are not double-counted with newly starting jobs. While sweeping, track the maximum value of `active`; that is \(\omega\), which equals the minimum room count.

Example:

~~~text
A: [9,11)
B: [10,12)
C: [11,13)

t=9:  start A       -> active=1
t=10: start B       -> active=2
t=11: end A first, start C second
      active 2 -> 1 -> 2
t=12: end B         -> active=1
t=13: end C         -> active=0

Maximum overlap = 2 rooms.
~~~

Reversing the order to process start before end at t=11 temporarily counts active=3 even though A and C do not overlap under [s,e), **overcounting rooms**. This is a common sweep-line tie-handling bug.

The sweep-line approach uses **O(n log n)** time to sort timestamps and **O(n)** memory to store events (if not working directly on the input structure). However, it does not supply a **roomId** per meeting; to assign specific rooms, use a heap with room IDs as in Section 7.

## 11. Edge Cases to Test

| Case | Expected behavior |
|---|---|
| No jobs | Minimum rooms equals **0** |
| Single job with start < end | Needs exactly **1** room |
| Two intervals [1,3), [3,5) | Non-overlapping; uses **1** room |
| Two intervals [1,4), [2,5) | Overlapping; needs **2** rooms |
| Three intervals [1,5), [2,6), [3,7) | All active at t=3; needs **3** rooms |
| Multiple jobs starting simultaneously | Every positive-duration job is active at start; needs enough rooms |
| Very long interval enclosing many small ones | The long job's room is held throughout; small jobs reuse other rooms over time |
| Jobs arriving out of start order | Must sort first or use an online structure maintaining order |
| Start = end | Rejected by Java example; if empty intervals allowed, adjust handling |
| Start > end | Invalid input, must be rejected |
| Negative timestamps | `int` comparisons still work if time model allows; just need start < end |
| Very large timestamps or cleanup delay added | Use overflow-safe comparisons; widen integer type when adding delay |
| Multiple rooms finishing at same hour | All free; heap breaks ties by roomId without changing room count |
| Input must stay unchanged | Java code sorts a copy of `(index, record)` pairs, leaving original list untouched |

If only one room exists or input jobs are **mutually non-overlapping**, the algorithm always reuses one `roomId` after the first job. If all jobs **mutually overlap**, the room count equals n. These two extremes are handy for checking lower/upper result bounds.

## 12. Common Implementation Mistakes

1. **Confusing with maximum activity selection:** partitioning must not drop jobs; all jobs must be assigned while minimizing rooms.
2. **Not sorting by start:** availability checks can fail when processing out of chronological order.
3. **Using `end < start` under `[s,e)`:** counts touching intervals as overlapping, allocating extra rooms.
4. **Using `end <= start` under closed `[s,e]`:** lets two intervals occupy the boundary timestamp in the same room.
5. **Picking any room without checking availability:** can assign two overlapping meetings to one room.
6. **Thinking the heap only holds active meetings:** the room-ID version must retain **one ready time for every room**, including idle ones.
7. **Popping all free rooms from the heap without saving their IDs:** loses reusable rooms and unnecessarily allocates new ones.
8. **Storing only `end` in the heap when `roomId` is required:** knowing when a room is free does not tell you which room was assigned.
9. **Forgetting to update `end` after reusing a room:** the room may receive an overlapping job because the heap still holds its old finish time.
10. **Leaving tie order undefined for equal starts:** room count can stay right while output `roomId` becomes non-reproducible, especially in stdout tests.
11. **Claiming O(n) total time:** sorting and heap operations bring total time to **O(n log n)** in the general case.
12. **Equating heap size with active job count:** the heap can hold idle rooms; heap size equals **created** rooms, not concurrent meetings at the current time.
13. **Miscounting simultaneous events in sweep line:** under `[s,e)`, process `end` before `start`.
14. **Losing original record identities:** sorting data before room assignment changes reporting order; store ID/index to restore job order.
15. **Ignoring cleanup/buffer time between jobs:** in practice a room ending a meeting at 11 might not be ready at 11.
16. **Applying simple greedy to rooms with individual constraints:** equipment, capacities, groups, or priorities turn the problem into harder resource allocation.

## 13. Self-Practice Exercises

**Exercise 1 — Touching intervals.** Given [1,3), [3,5), [5,7), what is the minimum number of rooms?

*Answer:* **1 room**. Each interval finishes right when the next starts; under [s,e), they do not overlap.

**Exercise 2 — Three simultaneous intervals.** Given [1,5), [2,6), [3,4), find a lower bound on room count and an optimal assignment.

*Answer:* At t=3, all three are active so **at least 3 rooms** are needed. Assigning each to a distinct room uses 3 rooms, so optimal is **3**.

**Exercise 3 — Should we pop all free rooms?** The heap has entries (5,1), (6,2), (9,3); a new job starts at 10 and ends at 12. What should be done?

*Answer:* Popping **one** earliest-free room, e.g., room 1, and pushing (12,1) onto the heap suffices. Rooms 2 and 3 remain in the heap with their old finish times and can be reused by later jobs. Do not remove all of them unless another structure retains the free room IDs.

**Exercise 4 — Proving greedy.** When a new job starts at s while the heap has r entries and the minimum entry has end > s, why must room r+1 be opened?

*Answer:* All r rooms have a prior job starting no later than s and ending after s; thus all are busy at s. The new job also starts at s with positive duration, creating **r+1 simultaneous jobs**. They cannot fit into r rooms.

**Exercise 5 — Event-sweep rule.** Given A=[2,4), B=[4,6), if `start` is processed before `end` at t=4, what goes wrong?

*Answer:* It temporarily counts two concurrent jobs and reports 2 rooms needed, even though A finished when B started. Under [s,e), process **end before start** at equal timestamps.

**Exercise 6 — Different objectives.** Given 100 meetings, can "fit the maximum number of meetings into one room" and "assign all meetings into the fewest rooms" use the same earliest-finish selection algorithm?

*Answer:* **No.** The first problem allows dropping meetings and typically uses earliest-finish greedy. The second must keep **all 100 jobs**, sorting by start and using a min-heap of room free times to minimize rooms.

**Takeaway:** For positive-duration **[start,end)** intervals, sort by **start ascending** and always check the **room with the smallest end**. If **end <= start**, reuse that room; otherwise, create a new room. Every time a new room is created, there is a witness of that many overlapping jobs at the same moment, so the algorithm achieves the **minimum room count equal to maximum overlap \(\omega\)**. Using a min-heap assigns rooms in **O(n log n)** time while guaranteeing no two overlapping intervals share a room.
