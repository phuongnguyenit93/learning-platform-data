# One-to-One, One-to-Many, and Many-to-Many Relationships

## Learning Objectives

After this lesson, you can:

- Distinguish **one-to-one (1:1)**, **one-to-many (1:N)**, and **many-to-many (N:M)** relationships based on business rules rather than merely looking at data shape.
- Describe **cardinality**, **optionality/mandatoriness**, **identity**, and **referential integrity** for each relationship.
- Choose representations using records, foreign keys, mappings, lists/sets, or link records; recognize when a relationship needs its own data.
- Write lookup and data transformation operations separated from the storage model, avoiding multiple hard-to-synchronize state copies.
- Consider relationship design in the Data-Oriented Programming style: explicit contracts, controlled mutable state, appropriate memory layout, and optimization for actual access patterns.

## 1. What Question Does a Data Relationship Answer?

A record describes **an entity**: a user, profile, course, or enrollment. A relationship describes **which entities are linked together and how many times they are allowed to link**.

For example, in a learning platform:

- A user can have at most one extended profile; each profile belongs to exactly one user.
- An author can create many courses; each course has exactly one author.
- A student can enroll in many courses; a course can have many students.

These sentences describe three different rules. Turning them into data structures is the work of designing a **data contract**, not merely picking variable types.

In Data-Oriented Programming (DOP), we typically prefer explicit data values and processing functions separated from storage structures. Relationships can be represented using **IDs**, link records, and query indexes, so a program does not need to construct a tangled object graph of circular references just to know who relates to whom.

## 2. Cardinality and Optionality

**Cardinality** states how many entities on one side are permitted to link to one entity on the other side. The notations 1:1, 1:N, and N:M usually speak about the **maximum count**. They do not sufficiently state the **minimum count**.

For example:

| Business Statement | One Side | Other Side | Relationship Type |
|---|---|---|---|
| A user has 0 or 1 profile; a profile must belong to 1 user | User → Profile: 0..1 | Profile → User: 1 | 1:1 optional on the profile side |
| An author creates 0 or many courses; each course needs 1 author | Author → Course: 0..N | Course → Author: 1 | 1:N |
| A student takes 0 or many courses; each course has 0 or many students | Student → Course: 0..N | Course → Student: 0..N | N:M |

The notations **0..1**, **1..1**, **0..N**, and **1..N** clarify 1:1/1:N/N:M further. Minimum counts affect data validation:

- **0..1**: having no link is still a valid state.
- **1..1**: there must be exactly one link.
- **0..N**: the relationship collection may be empty.
- **1..N**: there must be at least one link.

Do not conflate **"no relationship"** with **"ID equals 0"** or a dummy placeholder code string. If a link is optional, use an explicitly modeled missing value, such as a nullable field (**None**) or the absence of a record in the relationship table.

### 2.1. Visualizing the Three Models

~~~mermaid
flowchart TB
  subgraph A["One-to-one (1:1)"]
    U1["User U1"] --- P1["Profile P1"]
  end
  subgraph B["One-to-many (1:N)"]
    AU["Author U2"] --> C1["Course C1"]
    AU --> C2["Course C2"]
    AU --> C3["Course C3"]
  end
  subgraph C["Many-to-many (N:M)"]
    S1["Student U3"] --> E1["Enrollment U3/C1"]
    S1 --> E2["Enrollment U3/C2"]
    S2["Student U4"] --> E3["Enrollment U4/C1"]
    E1 --> K1["Course C1"]
    E2 --> K2["Course C2"]
    E3 --> K1
  end
~~~

In the many-to-many model, the **Enrollment** record acts as an **associative entity**. It does not merely connect two IDs; it can also store enrollment status, enrollment timestamp, and progress.

## 3. Identity and Referential Integrity

A relationship must point to the **right entity**. A record can be renamed, change display details, or move positions in a list, so names and array indexes are rarely suitable as long-term identifiers.

For instance, instead of linking a course to an author's name:

~~~python
course = {
    "course_id": "C-101",
    "author_name": "Lan",
}
~~~

use a stable key:

~~~python
course = {
    "course_id": "C-101",
    "author_id": "U-010",
}
~~~

The author's display name is looked up from the **User** record with ID **U-010**. Renaming the author does not require editing every course.

**Referential integrity** means links point to existing entities and satisfy domain rules. For example:

1. Every **course.author_id** must point to a valid User.
2. Every **profile.user_id** must point to an existing User and must not duplicate across two Profiles.
3. Every **enrollment.student_id** and **enrollment.course_id** must point to existing entities.
4. If the contract permits only one active enrollment per student–course pair, the system must enforce that uniqueness rule.

In relational databases, primary keys, foreign keys, and **UNIQUE** constraints can enforce many of these rules. In memory, data can be checked at ingestion time, at index-building time, or before publishing a new version.

## 4. One-to-One Relationships (1:1)

### 4.1. Example: User and Profile

A User may not have filled out an extended profile yet. Once a Profile exists, it belongs to that exact User, and a User cannot have two profiles.

Represented as separate records:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class User:
    user_id: str
    email: str

@dataclass(frozen=True)
class Profile:
    user_id: str
    display_name: str
    bio: str
~~~

The **Profile.user_id** field serves both as the join key to User and as a unique key for Profile. Therefore, a User has at most one Profile.

In Python, an index can be created:

~~~python
users_by_id = {
    "U-010": User("U-010", "lan@example.org"),
    "U-011": User("U-011", "minh@example.org"),
}

profiles_by_user_id = {
    "U-010": Profile("U-010", "Lan", "Learning data design"),
}

def find_profile(user_id, profiles_by_user_id):
    return profiles_by_user_id.get(user_id)

assert find_profile("U-010", profiles_by_user_id) is not None
assert find_profile("U-011", profiles_by_user_id) is None
~~~

Here:

- A lookup map keyed by **user_id** directly expresses the **at most one** rule.
- Absence of a matching key means **no profile yet**, distinct from a profile that exists with an empty **bio**.
- Because map keys are always unique, we cannot have two Profiles for the same key **in the resulting map**. However, when loading from a list, we must **detect duplicates** instead of silently overwriting.

Example check before building the index:

~~~python
def index_profiles(profiles, users_by_id):
    result = {}
    for profile in profiles:
        if profile.user_id not in users_by_id:
            raise ValueError("Profile points to a non-existent User")
        if profile.user_id in result:
            raise ValueError("One User has multiple Profiles")
        result[profile.user_id] = profile
    return result
~~~

### 4.2. Should They Be Merged into One Record?

You can merge both field groups into a single User record if they are always created, read, updated, and deleted together. However, splitting into User and Profile is useful when:

- Profile is optional and many users do not have one yet.
- Security rules or lifecycles differ.
- Most queries only need account info without extended profile fields.
- Profile payloads are large and on-demand loading is beneficial.

Conversely, splitting too finely forces every operation to chase multiple IDs and records, making the design harder to follow and slower. A 1:1 cardinality **does not mandate** storing data in two tables or two objects; that is a physical representation decision based on usage.

## 5. One-to-Many Relationships (1:N)

### 5.1. Example: One Author, Many Courses

Each Course requires exactly one author. Each User can author 0, 1, or many Courses.

~~~python
@dataclass(frozen=True)
class Course:
    course_id: str
    author_id: str
    title: str

courses = (
    Course("C-101", "U-010", "Data Foundations"),
    Course("C-102", "U-010", "API Design"),
    Course("C-103", "U-011", "Distributed Systems"),
)
~~~

The relationship is stored in the **many → one** direction: each Course holds one **author_id**. This is usually the simplest representation because each child record only needs to store a single key.

When you need to look up all courses by an author, you can build a secondary reverse index:

~~~python
from collections import defaultdict

def index_courses_by_author(courses, users_by_id):
    groups = defaultdict(list)
    for course in courses:
        if course.author_id not in users_by_id:
            raise ValueError("Course points to a non-existent author")
        groups[course.author_id].append(course)
    return {
        author_id: tuple(items)
        for author_id, items in groups.items()
    }

courses_by_author = index_courses_by_author(courses, users_by_id)
assert len(courses_by_author["U-010"]) == 2
~~~

The index above has these characteristics:

- **Course.author_id** is the source relationship.
- **courses_by_author** is **derived** data to speed up queries by author.
- An author with no courses yet may be absent from the index; query helpers can return an empty tuple.
- When the Course collection changes, the index must be rebuilt or updated consistently with the source.

Avoid keeping a mutable list of courses on User **while simultaneously** keeping **author_id** on Course as two independent sources of truth, unless the system has an explicit synchronization mechanism.

### 5.2. Which Side Holds the Foreign Key?

In 1:N, the foreign key usually lives on the N side, for example:

~~~text
users
  U-010
  U-011

courses
  C-101, author_id = U-010
  C-102, author_id = U-010
  C-103, author_id = U-011
~~~

Storing all **course_ids** in a field on User makes finding a User's courses easy, but updating lists when a Course changes authors creates synchronization work. In a document model, embedding a child list can make sense when children share the same lifecycle and are always loaded together. Decisions should depend on update patterns, child collection size, and query patterns.

### 5.3. When a Relationship Is 1:N but Data Requires at Least One Element

Suppose a rule requires every published course to have **at least one** lesson. Then:

- A draft Course may have 0 Lessons.
- A published Course needs 1 or more Lessons.

The physical relationship can still be 1:N, while the **minimum** rule depends on business state. This is usually not fully expressible with list types alone; it requires validation at the transition to **published**.

## 6. Many-to-Many Relationships (N:M)

### 6.1. Example: Students and Courses

A student can take many courses, and a course can have many students. Simply adding **student_ids** to Course and **course_ids** to User forces the system to edit two lists for every enrollment. If one side updates and the other fails, data becomes inconsistent.

The usual solution is creating a **link record**:

~~~python
@dataclass(frozen=True)
class Enrollment:
    student_id: str
    course_id: str
    status: str

enrollments = (
    Enrollment("U-010", "C-103", "active"),
    Enrollment("U-011", "C-101", "active"),
    Enrollment("U-011", "C-102", "completed"),
)
~~~

Each Enrollment connects **one** User and **one** Course. Multiple Enrollment records form the N:M relationship between User and Course.

In the data domain, this relationship may carry extra information: enrollment date, learner role, progress, grade, or status. Then the link record is no longer a "pure join wire" but a **business entity** with its own contract.

### 6.2. Choosing Keys for Link Records

If the contract states **a student has at most one enrollment record per course**, the pair **(student_id, course_id)** is an appropriate natural key:

~~~python
def index_enrollments(enrollments, users_by_id, courses_by_id):
    result = {}
    for enrollment in enrollments:
        if enrollment.student_id not in users_by_id:
            raise ValueError("Student does not exist")
        if enrollment.course_id not in courses_by_id:
            raise ValueError("Course does not exist")

        key = (enrollment.student_id, enrollment.course_id)
        if key in result:
            raise ValueError("Duplicate student and course pair")
        result[key] = enrollment
    return result
~~~

If a student is allowed to **enroll multiple times** in the same course across different terms or cohorts, the two-ID pair **is no longer a unique key**. You can add **enrollment_id**, **term_id**, or **attempt_no** and adjust validation rules. Never automatically deduplicate rows sharing the pair if they represent distinct meaningful participations.

### 6.3. Indexes for Both Query Directions

A link table/collection can answer two questions:

1. Which courses is student U-011 taking?
2. Which students are in course C-101?

If every query scans all Enrollments, query cost is typically **O(E)** where **E** is the number of link records. Derived indexes can be built for both directions:

~~~python
from collections import defaultdict

def enrollment_indexes(enrollments):
    course_ids_by_student = defaultdict(set)
    student_ids_by_course = defaultdict(set)

    for enrollment in enrollments:
        course_ids_by_student[enrollment.student_id].add(
            enrollment.course_id
        )
        student_ids_by_course[enrollment.course_id].add(
            enrollment.student_id
        )

    return (
        {k: frozenset(v) for k, v in course_ids_by_student.items()},
        {k: frozenset(v) for k, v in student_ids_by_course.items()},
    )

courses_of_student, students_of_course = enrollment_indexes(enrollments)
assert courses_of_student["U-011"] == frozenset({"C-101", "C-102"})
assert students_of_course["C-101"] == frozenset({"U-011"})
~~~

**Set** and **frozenset** are used when membership and uniqueness matter while order carries no meaning. If you need to display courses by enrollment timestamp, **sort by the time field** or store a well-defined ordered sequence; do not depend on set iteration order.

Indexes are **projections** of the source data. In systems using immutable data, they can be built from an Enrollment snapshot and published atomically as a consistent version. In systems allowing in-place mutation, adding or removing relationships must update related indexes atomically or trigger a rebuild mechanism.

### 6.4. Many-to-Many Is Not a List of Lists

For instance, storing a **List[List[Course]]** across all Users creates problems:

- Each User's Course list might hold **full copies** of course records.
- Changing a course title requires updating multiple places.
- There is no explicit identifier to detect duplicate enrollments.
- Canceling a course requires scanning and modifying many lists.

Using **IDs** and link records expresses the nature of the relationship more cleanly. Lookup indexes can be constructed separately to meet performance needs.

## 7. SQL Representation: A Comparison Example

Relationship rules are database-independent, but SQL expresses key and cardinality constraints quite directly. Simplified example:

~~~sql
CREATE TABLE users (
    user_id VARCHAR(40) PRIMARY KEY,
    email VARCHAR(200) NOT NULL
);

-- A User has at most one Profile; a Profile belongs to one User.
CREATE TABLE profiles (
    user_id VARCHAR(40) PRIMARY KEY REFERENCES users(user_id),
    display_name VARCHAR(200) NOT NULL
);

-- An author can have many Courses; each Course has one author.
CREATE TABLE courses (
    course_id VARCHAR(40) PRIMARY KEY,
    author_id VARCHAR(40) NOT NULL REFERENCES users(user_id),
    title VARCHAR(200) NOT NULL
);

-- Many students and many Courses; each pair has at most one Enrollment.
CREATE TABLE enrollments (
    student_id VARCHAR(40) NOT NULL REFERENCES users(user_id),
    course_id VARCHAR(40) NOT NULL REFERENCES courses(course_id),
    status VARCHAR(30) NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
~~~

These constraints describe:

- **profiles.user_id** is both primary key and foreign key: each User has at most one Profile.
- **courses.author_id** is a required foreign key, with **no UNIQUE** constraint on it: multiple Courses may share an author.
- **enrollments** uses a two-column primary key: each student–course pair appears at most once.

Some business rules still need to be added at the application layer or via other database mechanisms, such as "a published course must have at least one lesson," "User must hold a student role," or "cannot enroll in a closed course." Different DBMSs vary in configuration, foreign-key enforcement, and cascading delete behavior; verify your specific system.

### 7.1. Do Not Confuse the Relationship with the Query Method

The same relationship can be accessed via:

- **JOIN** in a relational database.
- **Dict/Map** ID lookups in memory.
- **Edge lists** or **adjacency lists** in graph algorithms.
- **ID columns** and index arrays in batch-processing systems.

These are different **representations and query methods** for the same contract. Choose structures based on processing requirements first, then decide physical storage and necessary indexes.

## 8. How Do You Update Relationships Without Contradictions?

### 8.1. Have Only One Source of Truth

For 1:N, the source of truth can be **Course.author_id**. For N:M, the source of truth can be the **Enrollment** collection. Mappings such as:

- **courses_by_author**
- **course_ids_by_student**
- **student_ids_by_course**

are derived indexes that can be rebuilt from source data.

Storing the source relationship while independently editing indexes introduces risk:

~~~text
Change: Student U-011 withdraws from Course C-102

Enrollment source: deleted U-011/C-102
Student index:     still has U-011 -> C-102
Course index:      deleted C-102 -> U-011

=> Two queries return conflicting results.
~~~

Indexes in transactional systems must be updated within the same transaction or under a well-defined consistency mechanism. In memory, an easy-to-reason-about option is building **a new data version alongside new indexes** and swapping the published version once the whole set is complete.

### 8.2. Changing an Author or Deleting an Entity

Changing a Course's author means modifying a 1:N link. When doing so:

- The course ID stays the same.
- **author_id** changes from the old author to the new author.
- The author index must be updated or rebuilt.
- The system must verify the new author exists and has appropriate permissions.

When deleting a User who authors Courses, decide the policy: **reject deletion**, **transfer ownership**, **cascade delete dependents**, or **retain historical data with a valid placeholder/representation**. That is a business decision; it cannot be deduced solely from the 1:N ratio.

Similarly, deleting a Course may need to handle Enrollments referencing it. Clearly specify history-retention goals, constraint conditions, and cascading delete rules.

### 8.3. Immutability Helps Lock Down a Relationship Version

Example of a data packaging result:

~~~python
from dataclasses import dataclass
from types import MappingProxyType

@dataclass(frozen=True)
class LearningSnapshot:
    courses: tuple[Course, ...]
    enrollments: tuple[Enrollment, ...]

snapshot = LearningSnapshot(
    courses=tuple(courses),
    enrollments=tuple(enrollments),
)
~~~

In this example, tuples keep fixed structures and **Course**, **Enrollment** are immutable dataclasses with string fields. A snapshot can be used to compute indexes and run reads over the same fixed dataset. When updates are needed, create a new version rather than mutating data currently referenced by readers.

**Note:** **frozen=True** only prevents attribute reassignment at the dataclass level; if a field holds a mutable list/dict, the object itself is not deeply immutable. **MappingProxyType** creates a read-only view that still reflects mutations to the underlying dict, so it does not turn a source into a snapshot on its own. When a map snapshot is needed, keep a private copy or use a suitable immutable mapping type.

You do not need to create a snapshot on every operation if link counts are huge. Changes can accumulate in an exclusively owned area, pass integrity validation, and then be published in batches.

## 9. Query Patterns and Performance Costs

For a dataset with **U** users, **C** courses, and **E** enrollment records, the scales of the three groups may differ greatly. Indexes should be selected based on frequent queries:

| Query | Suitable Data / Index | Typical Cost |
|---|---|---|
| Get Course by ID | Map: course_id → Course | Average O(1) with hash map |
| Get Profile of User | Map: user_id → Profile | Average O(1) with hash map |
| Get all Courses by author | Map: author_id → Course group | Fast group lookup; return O(author's Courses) |
| Check if student enrolled in course | Set/Map of (student_id, course_id) pairs | Average O(1) with hash set/map |
| Get all courses of student | Map: student_id → list/set of course_id | Fast lookup; iterate O(student's courses) |
| Count students across all courses | Scan Enrollments and count by course_id | O(E) for a single aggregation pass |

These complexities reflect common hash-structure models, not absolute timing guarantees. They omit index-building cost, memory overhead, cache misses, and disk/network I/O.

### 9.1. Read-Heavy or Write-Heavy?

If the system reads a course's student list constantly while enrollments rarely change, the **student_ids_by_course** index is very helpful. If updates arrive relentlessly every second while reverse queries are rare, maintaining extra indexes may incur unnecessary write and memory overhead.

If relationships change in batches, one strategy is:

1. Receive updates in a private writable staging area.
2. Validate foreign keys, cardinality, uniqueness, and invariants.
3. Build or update necessary indexes.
4. Publish a consistent version for reader functions.

This aligns with separating processing from data representation and reducing uncontrolled shared mutable state.

### 9.2. Memory Locality and Access Costs

An object model might store **User** pointing directly to many **Courses**, and each Course pointing back to many Users. Traversing may hop across scattered objects in memory, degrading locality.

In systems processing millions of links, consider:

- Storing links via **IDs or small indexes** in homogeneous arrays.
- Grouping relationships sharing a source key for contiguous iteration.
- Using **CSR (Compressed Sparse Row)** layouts for large graphs with frequent neighbor reads and rare updates.
- Keeping lookup indexes or positions to avoid scanning all links.

Simple parallel-array example:

~~~python
student_ids = ["U-010", "U-011", "U-011"]
course_ids = ["C-103", "C-101", "C-102"]

for index in range(len(student_ids)):
    print(student_ids[index], course_ids[index])
~~~

Both sequences must preserve the rule that **the same index belongs to the same relationship**. This is a conceptual version of Structure of Arrays (SoA). In Python, a **list** holds references to objects, so this example does not guarantee contiguous integer layout or SIMD. When performance is decisive, use appropriate array structures and implementations, then measure empirically.

### 9.3. Connection to ECS and Batch Processing

In **Entity-Component-System (ECS)**, Entities are typically IDs; Components hold data; Systems process required component groups. Parent–child, team–member, or entity–entity relationships can be represented via IDs or separate link tables.

If a System batch-updates many components, chasing object references repeatedly causes random memory access. Grouping components/relationships by access pattern facilitates cache optimization, batch processing, and sometimes SIMD. However, complex N:M relationships do not magically become fast merely by switching to ECS. You must evaluate how link edges are queried, how often edges are added/removed, and index maintenance costs.

**SIMD** is mainly useful when applying a uniform operation across many values. Key-based relational joins and random access are often harder to vectorize than linear operations over numeric arrays; hence preprocessing and batch grouping are often considered.

## 10. Common Design Mistakes

### Mistake 1: "One-to-one" means records must exist on both sides

No. 1:1 states the upper bound on links, not whether the link is mandatory. A User can exist without a Profile if the contract is 0..1.

### Mistake 2: Using display names as relationship keys

Names can collide or change. Relationships should rely on stable IDs or guaranteed-unique business keys.

### Mistake 3: Both sides of N:M keep mutable lists as independent sources of truth

If both sides are updated separately, they easily drift out of sync. Establish a link collection or single canonical source, treating query directions as derived indexes.

### Mistake 4: Automatically dropping "duplicate" records without understanding the domain

Two records sharing **student_id** and **course_id** might be an error, or might represent two attempts in different terms. Unique keys must reflect the real contract.

### Mistake 5: Storing full entity copies inside every relationship

Embedding an entire Course inside each Enrollment can cause stale data and inflate sync overhead. Embed only for intentional historical snapshots and clearly document which state is captured.

### Mistake 6: Treating an index as source data

An author index or student index can be reconstructed from source records. Without defining the source of truth and update workflow, derived data easily becomes contradictory.

### Mistake 7: Optimizing by object count while ignoring query patterns

Fewer objects does not guarantee faster queries. A compact array representation may still scan all E links when querying for one student. A hash index using more memory might perform far better. Measure under real workloads.

## 11. Workflow for Designing Data Relationships

When adding a new relationship to a system, proceed step by step:

1. **Write it as business sentences:** "how many B's can one A have?" and "how many A's can one B have?"
2. **Record minimum and maximum counts:** 0..1, 1..1, 0..N, or 1..N.
3. **Define stable identifiers:** which key identifies each A, each B, and the link record?
4. **Pick the source of truth:** a foreign key on the N-side record, or a link record collection for N:M?
5. **Establish invariants:** valid foreign keys, no forbidden duplicates, mandatory relationships present.
6. **Define lifecycle:** what happens when changing ownership, unlinking, or deleting entities?
7. **Choose indexes by query:** which direction is read heavily, checks membership often, or needs sorting?
8. **Lock mutation/publication boundaries:** which data is updated in place, and which is a snapshot for readers?
9. **Measure performance on realistic data:** entity counts, link counts, N:M density, degree distribution, and update frequency.

For instance, one course with 20,000 students while most others have 10 creates heavily skewed query loads. Looking only at "average student count" can obscure the hottest access path.

## 12. Self-Check Exercises

### Exercise 1. Identify Cardinality and Mandatoriness

An application manages:

- Each order must have exactly one customer; each customer can have many orders.
- Each account can have at most one avatar; an avatar must belong to one account.
- Each employee can join many projects; each project can have many employees.

Classify each relationship and specify minimum/maximum counts in both directions.

**Hint:** Customer–Order is 1:N with Order → Customer = 1; Account–Avatar is 1:1 optional on the Avatar side; Employee–Project is N:M.

### Exercise 2. Choose Foreign Key Placement

For a relationship where one author has many posts, do you store **author_id** in Post or **post_ids** in Author? If you frequently need to look up all Posts by author_id, propose a suitable index and explain what the source of truth is.

**Hint:** Store author_id in each Post; build an author_id → Posts or post_ids index to speed up the reverse lookup.

### Exercise 3. Detect Duplicate Enrollments

Given the list:

~~~python
rows = [
    Enrollment("U-010", "C-101", "active"),
    Enrollment("U-010", "C-101", "active"),
    Enrollment("U-011", "C-101", "active"),
]
~~~

Write a function to detect duplicate **(student_id, course_id)** pairs. Then explain how you must change the contract and key if the system allows retaking the same Course across multiple terms.

**Hint:** Use a set to track seen pairs; if retaking is allowed, include term/attempt information in the unique key.

### Exercise 4. Resolve Inconsistent Data

In a system, **Enrollments** deleted record U-010/C-101, yet index **course_ids_by_student["U-010"]** still contains **C-101**. Show two ways to prevent this bug:

- One relying on atomic updates or transactions.
- One relying on immutable snapshots and rebuilding indexes from the source.

**Hint:** Both require specifying the source of truth and when validated state is published.

### Exercise 5. Data Relationships and Locality

A game has one million entities and team memberships. Each frame, a System needs to compute total score per team. Compare:

- Per entity, looking up a team object through a chain of references.
- Storing team–entity links by ID, grouping IDs by team, and processing in batches.

Which case can benefit cache? What happens if team membership changes constantly?

**Hint:** Grouping IDs by access pattern can reduce random memory access, though index update costs and component memory layout must also be measured.

### Exercise 6. Design a Relationship with Its Own Attributes

A student enrolls in a course with **enrolled_at**, **status**, and **final_score**. Why should this relationship not be modeled merely as a set of student IDs inside Course? Design the link record and define the unique key if each student may enroll only once.

**Hint:** Enrollment is a relationship record carrying its own data; the student–course ID pair serves as the unique key when business rules forbid repeat enrollment.

## Summary

**1:1** limits links to at most one entity per direction; **1:N** allows one side to link to many entities while each entity on the N side points to at most one entity on the 1 side; **N:M** allows multiple links in both directions and usually requires a link record. Every form must be paired with rules for **minimum counts, identity, uniqueness, referential integrity, and lifecycle**.

In Data-Oriented Programming, represent relationships with data having explicit contracts, designate a single source of truth, and build indexes for needed queries. Separate processing from relationship storage, control when updates happen and get published, and weigh memory costs, locality, ECS, and batch processing at large scale. Pick representations that clarify business rules first, then measure performance to tune.
