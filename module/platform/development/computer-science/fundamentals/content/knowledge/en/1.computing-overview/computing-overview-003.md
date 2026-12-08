# From a Real-World Problem to Model, Algorithm, Program, and Result

A useful program starts from a need in the real world: finding an available classroom, processing orders, forecasting electricity consumption, or looking up a route. Computers do not directly understand those needs. Designers must turn a real-world situation into a **sufficiently clear model**, describe a **solution algorithm**, implement it as a **program**, and verify whether **the result truly meets the original need**.

This is a core process of computer science. It connects computational thinking, information representation, logic, algorithms, data structures, and complexity; at the same time, it explains why a real-world program must also interact with an operating system, network, and database.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a real-world problem, model, algorithm, program, and result.
2. Turn a natural-language requirement into inputs, outputs, rules, and verification conditions.
3. Choose data representations, construct an algorithm, and estimate processing costs.
4. Read a complete program example and identify cases that need testing.
5. Explain the role of the operating system, network, and database when bringing an algorithm into a real-world application.

## 1. Big Picture: Five Layers of a Solution

~~~mermaid
flowchart TD
    A["Real-world problem<br/>Who needs what? Under what conditions?"]
    B["Model<br/>Data, assumptions, rules, constraints"]
    C["Algorithm<br/>Executable processing steps"]
    D["Program<br/>Source code running on a computer"]
    E["Result<br/>Returned values, real-world impact"]
    F{"Meets requirements?"}
    A --> B --> C --> D --> E --> F
    F -- "No" --> B
    F -- "Yes" --> G["Use, monitor, and improve"]
~~~

| Layer | Question to Answer | Artifact Produced |
| --- | --- | --- |
| Real-world problem | What difficulty do users face? What counts as solving it successfully? | Need description and success criteria |
| Model | Which factors matter, and how are they represented? | Data, assumptions, constraints, and specification |
| Algorithm | By what steps is input turned into output? | Procedure, pseudocode, and correctness analysis |
| Program | How does the machine carry out that procedure? | Source code, software components |
| Result | Is the output correct, useful, timely, and reliable? | Output, test evidence, and feedback |

The layers are related but not identical. A **model** is a simplification of a part of the world; an **algorithm** is a method for processing the model; a **program** is an implementation of the method in a programming language and execution environment. A correct algorithm can still produce wrong results if input data fails to reflect reality or the program implements the algorithm incorrectly.

## 2. Running Problem: Finding an Available Classroom

Suppose a school needs a feature: "Find rooms with enough seats, the required equipment, and no existing bookings during the requested time interval."

That statement is easy for humans to understand, yet a computer cannot execute it right away. We need to clarify:

- **Input:** list of rooms; capacity; equipment in each room; existing bookings; number of people; required equipment; start time and end time.
- **Output:** list of room codes satisfying all conditions, sorted ascending by code; an empty list if no room matches.
- **Rules:** a room has enough capacity when its capacity is greater than or equal to the number of people; the room's equipment must include all required equipment; the new interval must not overlap any existing booking.
- **Success criteria:** never include a room with a conflicting booking, never omit a qualifying room, and return the list in the declared order.
- **First-version scope limits:** time intervals belong to the same day in local time, and existing bookings are assumed valid; the problem only **searches** for rooms, without booking them yet.

The last condition is very important. "Finding an available room" and "booking a room" are two different operations: schedule state can change between lookup and booking confirmation.

### Sample Data and Expected Result

Request: **35 people**, requiring a **projector**, from **13:00 to 14:00**.

| Room | Capacity | Projector | Existing Bookings Today | Assessment |
| --- | ---: | :---: | --- | --- |
| P101 | 40 | Yes | 09:00–10:00, 13:30–15:00 | Invalid: overlaps 13:30–14:00 |
| P102 | 32 | Yes | 10:00–11:00 | Invalid: insufficient capacity |
| P103 | 48 | No | None | Invalid: missing projector |
| P104 | 45 | Yes | 14:00–15:00 | Valid: booking starts right when the class ends |

**Expected result:** a list containing only **P104**. This is an example we can verify by hand before writing code.

## 3. From Natural Language to a Computational Model

### 3.1. Choosing Which Information to Keep

In real life, a classroom also has a location, lighting, maintenance status, network quality, and many other attributes. We only include an attribute in the model when it affects the requirement being solved. Purposeful omission is called **abstraction**.

A minimal data model:

| Entity or Value | Representation | Meaning |
| --- | --- | --- |
| Room | Code, capacity, equipment set, list of bookings | Information needed to evaluate availability |
| Booking | Start timestamp and end timestamp | Time interval during which the room is already occupied |
| Request | Participant count, required equipment set, time interval | Search criteria |
| Result | List of room codes | Rooms simultaneously satisfying all criteria |

For example, a computer cannot compare times by "sensing" that 13:30 is later than 13:00. We can represent time within a day as **minutes since 00:00**: 13:00 becomes 780, 13:30 becomes 810, and 14:00 becomes 840. These integer values allow exact comparisons.

This model only works within its stated scope. If bookings span midnight or multiple time zones, dates, time zones, and time conversion rules must be added. Simplification is valid only when **assumptions are stated explicitly**.

### 3.2. Defining What "Overlap" Means

Adopt the **half-open** interval convention: including the start time and excluding the end time, written [start, end).

For two intervals A = [a₁, a₂) and B = [b₁, b₂), they **overlap** when both hold:

~~~text
a₁ < b₂  AND  b₁ < a₂
~~~

Examples:

- [13:00, 14:00) and [13:30, 15:00) overlap.
- [13:00, 14:00) and [14:00, 15:00) do not overlap: the room can be used back-to-back.
- [13:00, 14:00) and [12:00, 13:00) also do not overlap.

The half-open convention eliminates ambiguity at boundaries. If business rules require 10 minutes for cleaning between two classes, that is a **new constraint** to add to the model; one should not silently alter the definition of overlap.

### 3.3. Expressing Conditions in Logic

A room is valid when **all** of the following propositions are true:

1. Room capacity ≥ participant count.
2. The required equipment set is a subset of the room's available equipment set.
3. For **every** existing booking of the room, the requested time interval **does not overlap** with that booking.

This is an example of propositional logic and quantifiers: "and" combines conditions; "every" requires checking all bookings of the room. If even one condition is false, the room must be excluded. This specification is concrete enough for two different programmers to implement and compare results.

## 4. From Model to Algorithm

A straightforward approach is to inspect each room:

~~~text
RESULT ← empty list

FOR EACH room:
    IF capacity is insufficient: continue to next room
    IF required equipment is missing: continue to next room

    HAS_CONFLICT ← false
    FOR EACH existing booking of the room:
        IF booking overlaps requested interval:
            HAS_CONFLICT ← true
            STOP checking bookings of this room

    IF HAS_CONFLICT is false:
        APPEND room code to RESULT

SORT RESULT ascending by room code
RETURN RESULT
~~~

This is an **algorithm**, because the order of operations, decision branches, and termination conditions are well-defined. It does not depend on Python, Java, or any specific language.

### Why Does the Algorithm Return the Right Rooms?

We verify two properties:

- **No false positives:** a room code is added only after passing capacity, equipment, and all booking checks. Thus every room in the result satisfies the specification.
- **No false negatives:** every room is inspected. If a room meets all three conditions, no exclusion branch triggers, so its code is added to the result.

The algorithm terminates if both the room list and each room's booking list are finite. This reasoning addresses **method correctness**; we still need testing to catch bugs in actual code and data.

## 5. Implementing the Algorithm as a Program

Below is a self-contained Python example. Each booking stores two minute counts; each room stores capacity, equipment set, and existing bookings. The search function only computes and returns results without modifying schedules.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Booking:
    start_min: int
    end_min: int


@dataclass(frozen=True)
class Room:
    code: str
    capacity: int
    equipment: frozenset[str]
    bookings: tuple[Booking, ...]


def overlaps(a_start: int, a_end: int,
             b_start: int, b_end: int) -> bool:
    return a_start < b_end and b_start < a_end


def find_available_rooms(
    rooms: list[Room],
    start_min: int,
    end_min: int,
    participants: int,
    required_equipment: frozenset[str],
) -> list[str]:
    if not 0 <= start_min < end_min <= 24 * 60:
        raise ValueError("Invalid time interval")
    if participants <= 0:
        raise ValueError("Participants must be greater than 0")

    available = []
    for room in rooms:
        if room.capacity < participants:
            continue
        if not required_equipment.issubset(room.equipment):
            continue

        has_conflict = any(
            overlaps(start_min, end_min, b.start_min, b.end_min)
            for b in room.bookings
        )
        if not has_conflict:
            available.append(room.code)

    return sorted(available)


rooms = [
    Room("P101", 40, frozenset({"may_chieu"}), (
        Booking(9 * 60, 10 * 60),
        Booking(13 * 60 + 30, 15 * 60),
    )),
    Room("P102", 32, frozenset({"may_chieu"}), (
        Booking(10 * 60, 11 * 60),
    )),
    Room("P103", 48, frozenset(), ()),
    Room("P104", 45, frozenset({"may_chieu"}), (
        Booking(14 * 60, 15 * 60),
    )),
]

result = find_available_rooms(
    rooms,
    start_min=13 * 60,
    end_min=14 * 60,
    participants=35,
    required_equipment=frozenset({"may_chieu"}),
)

print(result)  # ['P104']
~~~

Several decisions in the snippet have broader significance beyond this example:

- **Data types:** integers for minutes and capacity; strings for codes; sets for equipment; lists or tuples for collections of records. Choosing fitting representations makes operations easier to write and less ambiguous.
- **Logical conditions:** comparisons, subset checks, and checking whether at least one booking overlaps directly reflect the modeled rules.
- **Decomposition:** the overlap check is separated from room search so it can be read, tested, and reused independently.
- **Immutable data:** the sample records are not mutated in place, limiting side effects during search.
- **Input validation:** start time must be less than end time and participant count must be positive. The program assumes room and booking data from the source system have already been validated; a real application must validate source data as well.

Source code is not the algorithm itself: it is **one implementation** of the algorithm, with Python's specific data types, syntax, and error behavior.

## 6. Verifying Results: More Than Seeing the Program Run

A single run producing P104 is not enough to prove the software is correct. Output must be compared against **independently expected results** across different cases.

| Test Case | Input or Scenario | Expected Result |
| --- | --- | --- |
| Sample scenario | 35 people, projector required, 13:00–14:00 | Only P104 |
| Adjacent intervals | Query P104 for 13:00–14:00, existing booking starts at 14:00 | Not considered an overlap |
| Partial overlap | Query P101 for 13:00–14:00, existing booking starts at 13:30 | Excluded |
| No existing bookings | Enough seats, sufficient equipment, empty booking list | Included in results |
| Missing equipment | Enough seats but no projector | Excluded |
| No matching rooms | Request exceeds capacity of every room | Empty list |
| Invalid time range | 14:00–13:00 or 13:00–13:00 | Input error raised |
| Invalid participant count | 0 or negative number | Input error raised |

These cases can be turned into automated checks, for example:

~~~python
assert result == ["P104"]
assert overlaps(780, 840, 810, 900) is True
assert overlaps(780, 840, 840, 900) is False

try:
    find_available_rooms(
        rooms, 840, 780, 35, frozenset({"may_chieu"})
    )
except ValueError:
    pass
else:
    raise AssertionError("Must reject invalid time interval")
~~~

The checks above are **practice test samples**, not a substitute for running a project's full test suite. When testing a real application, add duplicate room codes, malformed bookings, different dates, time-zone shifts, and database query failures.

Distinguish three layers of verification:

1. **Algorithmic correctness:** do the processing steps satisfy the written specification?
2. **Implementation correctness:** does the source code execute those steps accurately for valid and boundary inputs?
3. **Need correctness:** does the specification reflect what users truly need? For example, does the school require room-cleaning time or building restrictions?

A program can pass the first two layers and still fail at the third if the model omits a business rule.

## 7. Data Structures and Complexity Determine Scalability

For a handful of rooms, sequential scanning is easy to understand and fast enough. With hundreds of thousands of rooms and millions of bookings, how data is stored and queried can dominate response time.

Let **R** be the number of rooms, **B** be the maximum number of bookings for a room, and **K** be the number of selected rooms (K ≤ R).

- Each room requires checking capacity and equipment. Checking equipment depends on the number of items; if the equipment catalog is small, this can be treated as minor compared to the booking count.
- In the worst case, the algorithm checks up to B bookings per room: roughly **O(R × B)** overlap checks.
- Sorting K room codes takes **O(K log K)** time using standard comparison sorting.
- Auxiliary memory for the result list is **O(K)**, excluding input data and temporary sorting memory.

Because all R rooms must still be scanned even when there are no bookings, total time can be estimated as **O(R × (B + 1) + K log K)** if checking a small equipment set is treated as constant cost. This is **asymptotic complexity**: it describes how cost grows as data scales up, not the exact runtime in milliseconds.

| Organization Approach | Idea | When Worth Considering |
| --- | --- | --- |
| Room list, each room has a booking list | Sequential scan as in the example | Small data, need a simple, easily verifiable solution |
| Bookings sorted by timestamp | Use binary search or suitable structures to narrow potentially overlapping bookings | A room has many bookings and is queried frequently |
| Database indexes | Filter by date, room, capacity, or indexable fields before loading data | Large data, many concurrent users |
| Specialized interval structures | Store and query overlapping intervals efficiently | High volume of interval queries, complex data |

Changing data structures often alters algorithmic cost. However, optimization must be guided by real data: a slow database query or unstable network link can consume more time than the entire Python loop.

## 8. Where Does the Program Actually Run?

The Python example above receives data already in memory. In a room-booking application, data may reside in a database on a server and requests come from a browser over a network.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Browser
    participant A as Application Server
    participant DB as Database
    U->>C: Select date, time, participants, equipment
    C->>A: Send room search request
    A->>A: Validate input data
    A->>DB: Read rooms and existing bookings
    DB-->>A: Relevant data
    A->>A: Run room filtering algorithm
    A-->>C: Return matching rooms
    C-->>U: Display results or empty notice
~~~

Each component contributes to the final outcome:

- **Operating system:** manages the process running the application, allocates memory, schedules CPU time, and provides I/O and network connections. Program instructions ultimately execute on hardware through multiple software layers.
- **Network:** carries requests and responses between browser and server. Connections can be slow, drop, or send duplicate requests; the application must handle errors and timeouts.
- **Database:** persists rooms and bookings, supports queries and data constraints, and provides transactions on updates.
- **Application program:** validates data, enforces business rules, runs algorithms, and formats usable outputs.

**A special scenario:** two users query at the same time and both see P104 available. If both click "Book room" almost simultaneously, the system cannot simply trust the stale lookup result. The booking step must recheck the condition and write the booking using an appropriate concurrency mechanism, such as a locking transaction or an anti-double-booking constraint in the database. This is a classic example showing that a **correct search algorithm** is not enough to guarantee a **correctly operating system**.

In a real environment, you must also determine what data users are allowed to view, how booking permissions are authenticated, how failures are reported when the server is unresponsive, and how logs are recorded for incident investigation. These requirements arise when turning a computational solution into a reliable service.

## 9. From Computational Results to Real-World Value

A result can be logically right yet not useful. For instance, the system finds 50 valid rooms, while the user wants one in the nearest building. We must return to the **requirements definition** step and add ranking or location filtering criteria.

A practical improvement loop typically consists of:

1. **Observe the issue:** users spend too long finding rooms or frequently encounter schedule conflicts.
2. **Define metrics:** valid room recommendation rate; response time; booking success rate; how often users have to re-select a room.
3. **Model and solve:** choose appropriate data, rules, algorithms, and technologies.
4. **Test and deploy:** verify against sample cases, edge cases, and business requirements.
5. **Measure post-deployment:** adjust requirements or implementation based on errors, feedback, and metrics.

For example, if travel time between buildings must be calculated, the model can expand from a room list to a **graph** of buildings and paths. Graph algorithms may then fit better than simple list filtering. A change in the real-world problem can drive changes from data all the way to algorithms.

## 10. Common Mistakes When Turning a Problem into a Program

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Coding while requirements are vague | Team members interpret "available room" differently | Write inputs, outputs, constraints, and examples first |
| Choosing unsuitable data representations | Time or equipment comparisons fail | Agree on units, data types, and conventions |
| Ignoring edge cases | Back-to-back bookings are treated as overlapping | Test equal boundaries and empty intervals |
| Testing only one "happy" example | Bugs surface only on unusual data | Design normal, boundary, and invalid test cases |
| Focusing only on loop speed | Slowness caused by data queries or network | Measure each stage before optimizing |
| Confusing lookup results with booking commitment | Two people can book the same room | Check and update atomically during the booking step |
| Assuming input data is always valid | Wrong outputs or application crashes | Validate data at system boundaries |

## 11. Self-Practice

**Exercise 1 — Changing requirements.** Using the room table in Section 2, if the request is 45 people, projector optional, from 13:00 to 14:00, determine the result yourself. Explain step by step by capacity, equipment, and schedule.

*Reference answer:* P103 and P104 match. P101 and P102 lack 45 seats. P103 has no bookings; P104 has a booking starting at 14:00, which does not overlap the requested interval.

**Exercise 2 — Boundary bug.** Someone changes the overlap condition to "A start ≤ B end and B start ≤ A end". Construct an example showing why that condition fails under the half-open interval convention. How would you fix it?

**Exercise 3 — Changing the model.** A class ends at 14:00 and the room needs 15 minutes for cleaning. Add this new rule and state clearly how searching for a room at 14:00 changes.

**Exercise 4 — Performance analysis.** If the number of rooms increases 10x and each room still has at most B bookings, how does the worst-case number of overlap comparisons change? What can happen if the bookings per room also double at the same time?

**Exercise 5 — System design.** Describe a scenario showing why a database and transaction mechanism are needed in the booking operation even when the room-search function returns completely accurate results.

## Key Takeaways

- The **real-world problem** sets the goal; the **model** specifies what the machine needs to know; the **algorithm** specifies how to process it; the **program** lets the machine execute it; and the **result** must be checked against real-world needs.
- Computational thinking includes decomposition, pattern recognition, abstraction, and designing clear procedures. These steps come before programming syntax.
- Data representation, logical conditions, and data structures simultaneously affect correctness and performance.
- Testing must verify normal cases, boundary cases, invalid inputs, and overlooked business rules.
- When a program becomes a service, the operating system, network, database, concurrency handling, and operational quality are all part of the solution.

**Self-check question:** If an application computes accurately according to its algorithm yet still produces recommendations unusable in practice, which layer of the workflow would you inspect first, and what evidence would help you pinpoint the cause?
