# Choosing Nodes vs. Properties Based on Query Needs in a Graph Model

## 1. Design problem: the same data can be represented in multiple ways

In a **graph database**, we usually represent entities with **nodes**, links between entities with **edges/relationships**, and descriptive information with **properties**. However, when mapping business data to a graph, many concepts can be stored in two ways:

- A customer has a `city: "Hanoi"` property, or is linked to a `City` node representing Hanoi.
- A student has an array property `skills: ["JAVA", "SQL"]`, or is linked to two `Skill` nodes.
- A course has a `level: "BEGINNER"` property, or is linked to a `Level` node.
- A product has a `categoryCode: "BOOK"` property, or is linked to a `Category` node.

Both approaches can store the information. **Which approach makes sense depends on the questions the application actually needs to answer**: merely reading/filtering a value, or navigating from that value to other entities, managing a separate identity, and traversing multi-hop relationships?

For example, if a screen only displays a student's city, `cityCode` is an easy-to-use property. If the application must go from a student to a city, from the city to a geographic region, and then find courses held in that region, a `City` node with its associated edges may reflect the query requirements much better.

This lesson uses a **labeled property graph** and **Neo4j Cypher** syntax for illustration. Design principles apply to other graph engines, though exact syntax, property types, indexes, and constraints must follow the DBMS in use.

## 2. Distinguishing nodes, properties, and relationships

In a *property graph*:

- **Node** represents an object or concept that may have its own identity, such as `Student`, `Course`, `Skill`.
- **Property** is a value describing a node or relationship, such as `name`, `createdAt`, `level`, `progressPercent`.
- **Relationship** connects two nodes, with a type and direction, such as `ENROLLED_IN`, `HAS_SKILL`, `REQUIRES_SKILL`.

An overview example:

```text
(Student S01)
    | name = "Lan"
    | cityCode = "HN"
    |
    +----[:HAS_SKILL {since: 2026-01-01}]----> (Skill JAVA)
    |
    +----[:ENROLLED_IN {progressPercent: 70}]----> (Course C01)
                                                   | title = "Java Basics"
                                                   | level = "BEGINNER"
                                                   |
                                                   +--[:REQUIRES_SKILL]--> (Skill JAVA)
```

In the diagram, `name` and `level` are properties; `Student`, `Course`, and `Skill` are node labels; and `HAS_SKILL` and `ENROLLED_IN` are relationships. If a `Skill` entity is referenced by both students and courses, having a `Skill` node lets us traverse from one side of the relationship to the other.

A **node** is not identified by its label alone; many nodes can carry the `Student` label. When a stable identifier is needed, use a business ID property such as `studentId` or `skillCode` and declare an appropriate unique constraint.

## 3. Start from query questions, not from drawing a graph

Suppose a learning platform stores students, courses, and skills. The product team lists six requirements:

| Query requirement | Starting point | Data or relationships to access |
|---|---|---|
| Display a student's profile | `studentId` | Name, join date, city |
| List students in Hanoi | City code | Filter students sharing that code |
| Find students with Java skill | Java skill | Students who possess that skill |
| Find students sharing skills with S01 | Student S01 | Traverse through skills to reach other students |
| Find courses requiring Java skill | Java skill | Courses linked to that skill |
| Track individual enrollments and certificates | Enrollment instance | Status, progress, course, certificate, history |

The first three queries can be satisfied with properties in some cases. Yet queries that **traverse through skills**, connect students and courses, or manage individual enrollments make the need for nodes and relationships clear.

When designing, write down for each access pattern:

1. **What is known upfront?** An ID, skill name, city code, or course code?
2. **What is returned?** A single value, multiple entities, a set of neighbors, or multi-hop paths?
3. **How is it filtered/sorted?** Filtering on a property or inspecting links?
4. **What are the frequency and scale?** A few times a day or thousands of requests/second?
5. **How does the data change?** Renaming, changing labels, adding relationships, retaining history?
6. **Is separate identity/control needed?** Does that item have its own owner, status, permissions, or lifecycle?

A model can evolve as access patterns change, but key queries must serve as inputs to the initial design decision.

## 4. Cases where data should remain a property

A value is usually suitable as a **property** when it is primarily used for display, filtering, sorting, or calculation and **does not require an independent identity or independent relationships**.

Example:

```cypher
CREATE (s:Student {
  studentId: 'S01',
  name: 'Lan',
  cityCode: 'HN',
  joinedAt: date('2026-01-10'),
  active: true
});
```

### 4.1. Properties serving a detail screen

```cypher
MATCH (s:Student {studentId: 'S01'})
RETURN s.studentId, s.name, s.cityCode, s.joinedAt;
```

If the goal is only to read name, join date, and city code when opening a profile, **there is no need to create separate nodes for names or dates**. The `Student` node already holds enough data to answer.

### 4.2. Properties serving filtering and sorting

```cypher
MATCH (s:Student {cityCode: 'HN'})
WHERE s.active = true
RETURN s.studentId, s.name
ORDER BY s.name
LIMIT 20;
```

If the application frequently filters by city code, you can create an index on the property:

```cypher
CREATE INDEX student_city_code IF NOT EXISTS
FOR (s:Student) ON (s.cityCode);
```

For queries like the one above, a property can satisfy the requirement without creating extra nodes and relationships. **There is no rule that a value shared by many nodes must be split into a node.** Enum values such as `PENDING`, `ACTIVE`, and `BEGINNER` usually remain simpler when stored directly.

### 4.3. Properties enabling calculations or range comparisons

For example, `priceVnd`, `progressPercent`, `joinedAt`, and `createdAt` are often used in comparisons, date-range filters, or aggregations. These are natural candidates for properties:

```cypher
MATCH (s:Student)
WHERE s.joinedAt >= date('2026-01-01')
  AND s.joinedAt < date('2027-01-01')
RETURN s.studentId, s.joinedAt
ORDER BY s.joinedAt;
```

Turning every date into a `Date` node and linking all students to it can add unnecessary edges and traversal steps when the application only filters by date ranges. Modeling time as nodes makes sense only when you need temporal relationships or reasoning beyond simple range filters.

### 4.4. Arrays of simple values

If you only display a few tags for a student, you can store:

```cypher
CREATE (:Student {
  studentId: 'S02',
  name: 'Minh',
  interests: ['programming', 'music']
});
```

In Neo4j, a property can store **an array of primitive values of a supported type**. Do not assume you can store an arbitrary list of nested objects like a JSON document. When individual elements need IDs, relationships, or complex dynamic fields, consider nodes and edges.

## 5. Cases where data should be split into a node

A value becomes a **node** candidate when the application needs to manage it as an entity with its own identity or use it as an intermediate hub to traverse relationships.

### 5.1. Multiple entities reference the same concept

For example, many students have the Java skill; many courses also require the Java skill. You can create **one Skill JAVA node** and link the related sides:

```text
(Student S01) --HAS_SKILL--> (Skill JAVA) <--REQUIRES_SKILL-- (Course C01)
(Student S02) --HAS_SKILL-->      |
(Student S03) --HAS_SKILL-->      +--<-REQUIRES_SKILL-- (Course C02)
```

This is a sound model when `Skill` is a standardized, shared concept with a stable `skillCode`. From the `Skill` node, you can reach related students, courses, or certifications via graph paths.

### 5.2. Needing to traverse from one entity to another

The query "find students sharing skills with Lan" can traverse:

```text
(Student Lan) --> (Skill JAVA) <-- (Student Minh)
             \-> (Skill SQL)  <-- (Student Binh)
```

This is the **Student → Skill → Student** access pattern. If skills existed only inside string arrays on each student, the system would have to compare skill lists across many students; modeling `Skill` as a node provides direct links for traversal.

### 5.3. Concepts with their own properties and lifecycle

A skill might have:

```text
(:Skill {
  code: 'JAVA',
  displayName: 'Java',
  category: 'PROGRAMMING',
  active: true
})
```

If the platform needs to rename the display label from "Java Programming" to "Java", manage versions, or link skills to learning materials, managing a single node is usually cleaner than updating the repeated string `"Java Programming"` across many arrays.

However, a display name **should not serve as the identifying key** if the name can change. Use a code like `JAVA` or a dedicated ID so all links remain intact across renames.

### 5.4. Needing relationships between the values themselves

Example:

```text
(Skill SPRING_BOOT) -[:BUILDS_ON]-> (Skill JAVA)
(Skill JAVA)        -[:RELATED_TO]-> (Skill OOP)
```

If the application needs to find **prerequisite skills**, dependency chains, or learning path recommendations, those values clearly have relationships worth querying. Turning `Skill` into a node allows storing `BUILDS_ON` and traversing multiple hops.

Similarly, `City` or `Region` is usually worth modeling as a node if you need geographic relationships such as `BELONGS_TO`, `NEAR`, and `CONNECTED_TO`, rather than merely displaying a city name.

### 5.5. Needing independent permissions, statuses, or history

Suppose a `Certification` has an ID, issue date, issuer, revocation rules, and links to both a student and a skill. This is an entity with its own identity and lifecycle:

```text
(Student S01)-[:HOLDS]->(Certification CERT-77)-[:VALIDATES]->(Skill JAVA)
```

Creating a `Certification` node makes retrieving, revoking, and tracking individual certificates far more accurate than storing `"Java certified"` inside an array on the student.

## 6. When to use an edge with properties instead of a new node?

Once a concept is separated into a node, determine **which data belongs to the entity itself** and **which data belongs to the relationship**.

Example:

```text
(Student S01)
   |
   +--[:ENROLLED_IN {
          enrolledAt: 2026-02-01,
          progressPercent: 70
      }]-----------------------> (Course C01)
```

`progressPercent` is the progress **of student S01 in course C01**. It is not a general property of Student because a student can take multiple courses; nor is it a general property of Course because each student has different progress.

In Neo4j, you can place properties on the edge:

```cypher
MATCH (s:Student {studentId: 'S01'})
MATCH (c:Course {courseId: 'C01'})
MERGE (s)-[e:ENROLLED_IN]->(c)
ON CREATE SET
  e.enrolledAt = date('2026-02-01'),
  e.progressPercent = 70;
```

However, if an "enrollment" has its **own ID**, can be canceled and re-created, or has payments, certificates, refund requests, or event history linked directly to it, storing everything only on the edge can make the model hard to manage.

In that case, consider creating an intermediate node:

```text
(Student S01) --HAS_ENROLLMENT--> (Enrollment E100) --FOR_COURSE--> (Course C01)
                                          |
                                          +-- enrolledAt: 2026-02-01
                                          +-- progressPercent: 70
                                          +-- status: ACTIVE
                                          |
                                          +--HAS_CERTIFICATE--> (Certificate CERT-9)
```

| Requirement | `ENROLLED_IN` edge with properties | `Enrollment` node |
|---|---|---|
| Only need to know who is taking which course | Simple, direct | Adds one traversal hop |
| Store `enrolledAt` and current progress | Suitable | Also suitable |
| One student enrolls in the same course multiple times | Needs ID/rule to distinguish edges | Each enrollment has an `enrollmentId` |
| Payments, certificates tied to each enrollment | Hard to link directly to the relationship itself | Easy to connect to the Enrollment node |
| Need to update/cancel/audit each instance individually | Requires precise relationship identification | Has a clear business identifier |

**The "node vs. property" decision sometimes extends into "relationship property vs. separate node".** The same information may shift structure once the business begins managing it as an independent entity.

## 7. Example 1: is city a property or a node?

### Option A — property on Student

```text
(Student S01 {cityCode: "HN"})
(Student S02 {cityCode: "HN"})
(Student S03 {cityCode: "DN"})
```

Query finding students in Hanoi:

```cypher
MATCH (s:Student {cityCode: 'HN'})
RETURN s.studentId, s.name;
```

Advantages: fewer nodes, fewer edges, direct reads and updates of `cityCode`. If you only need to **filter by city code**, this structure is usually sufficient. You can create an index on `Student.cityCode` when student count and query frequency justify it.

Limitations: descriptive city information (local name, region code, administrative hierarchy, neighboring areas) has no single shared home. If a city code changes, the application needs corresponding update and synchronization rules.

### Option B — city as a node

```text
(Student S01) --LIVES_IN--> (City HN {name: "Hanoi"})
(Student S02) --LIVES_IN-->     |
                              +--PART_OF--> (Region NORTH)
(Student S03) --LIVES_IN--> (City DN {name: "Da Nang"})
```

Query finding all students in region `NORTH`:

```cypher
MATCH (s:Student)-[:LIVES_IN]->(:City)-[:PART_OF]->(r:Region {code: 'NORTH'})
RETURN s.studentId, s.name;
```

Advantages: regions, cities, and students have their own relationships; you can query by region or city and maintain a centralized city catalog. Limitations: extra nodes/edges, extra traversal hops, and the need to maintain integrity of geographic links and codes.

**Having thousands of students in the same city does not automatically force creating a City node.** The decision depends on whether the application asks questions about **a city as a connected entity** or merely needs a value to filter by. For simple filtering, an index on a property can fully satisfy the need.

## 8. Example 2: are skills an array property or Skill nodes?

### Option A — string list on Student

```cypher
CREATE (:Student {
  studentId: 'S10',
  name: 'Lan',
  skills: ['JAVA', 'SQL']
});
```

Query finding students with `JAVA`:

```cypher
MATCH (s:Student)
WHERE 'JAVA' IN s.skills
RETURN s.studentId, s.name;
```

This approach is easy to understand if you only need to store a few skills for display or simple filtering. However, at large scale, inspect the **DBMS execution plan**: do not assume membership checks inside a list property are always indexed as efficiently as a query starting from a `Skill` node.

Storing strings inside per-node arrays also raises questions: are `JAVA`, `Java`, and `Java SE` considered the same skill? Who maintains the canonical catalog? Once prerequisite relationships between skills enter the picture, string arrays become awkward.

### Option B — skill as an identifiable node

```text
(Student S10) --HAS_SKILL--> (Skill JAVA)
                                |
                                +--BUILDS_ON--> (Skill OOP)
(Student S11) --HAS_SKILL--/

(Course C10) --REQUIRES_SKILL--> (Skill JAVA)
```

Query finding students with Java:

```cypher
MATCH (k:Skill {code: 'JAVA'})<-[:HAS_SKILL]-(s:Student)
RETURN s.studentId, s.name;
```

Query finding courses requiring Java:

```cypher
MATCH (k:Skill {code: 'JAVA'})<-[:REQUIRES_SKILL]-(c:Course)
RETURN c.courseId, c.title;
```

Two-hop query "who shares skills with S10?":

```cypher
MATCH (source:Student {studentId: 'S10'})-[:HAS_SKILL]->(k:Skill)
      <-[:HAS_SKILL]-(other:Student)
WHERE other.studentId <> source.studentId
RETURN other.studentId AS studentId,
       count(DISTINCT k) AS sharedSkillCount
ORDER BY sharedSkillCount DESC, studentId;
```

In the node approach, `Skill` becomes an **anchor (traversal starting point)** and an entity shared across multiple relationships. In return, you must manage Skill nodes, edges, ID constraints, duplicates, and traversal queries.

### Choosing by requirement

| Requirement | `skills` array | `Skill` node and edges |
|---|---|---|
| Display a few skills on a profile | Suitable | Requires traversing to fetch the list |
| Filter students having one skill code | Usable, inspect performance | Can start directly from the Skill node |
| Shared skill catalog, single-place rename | Must sync duplicated data | Centralized management |
| Find students sharing skills | Must compare values across records | Clear `Student → Skill → Student` pattern |
| Recommend courses by skills/prerequisites | Hard to express deeper links | `REQUIRES_SKILL`, `BUILDS_ON` relationships |
| Few static tags per student, no graph queries | Minimal structure, simple | Likely over-modeling |

## 9. Self-contained Neo4j example: moving purposefully from property to node

Suppose the product initially stored `skills` as an array, but later needs to answer "which students and courses share the same skill?". We can design the new graph in a **test database**. The queries use Neo4j Cypher syntax supporting `CREATE CONSTRAINT ... IF NOT EXISTS`.

### 9.1. Identity constraints before creating data

```cypher
CREATE CONSTRAINT student_id_unique IF NOT EXISTS
FOR (s:Student)
REQUIRE s.studentId IS UNIQUE;

CREATE CONSTRAINT skill_code_unique IF NOT EXISTS
FOR (k:Skill)
REQUIRE k.code IS UNIQUE;

CREATE CONSTRAINT course_id_unique IF NOT EXISTS
FOR (c:Course)
REQUIRE c.courseId IS UNIQUE;
```

A unique constraint ensures no two nodes with the same label share the **same specified key value**. It does not by itself guarantee every node must possess that property; if existence or node-key constraints are needed, select the corresponding feature supported by your version/edition or validate at the business layer.

### 9.2. Creating independent nodes by stable ID

```cypher
MERGE (s1:Student {studentId: 'S01'})
ON CREATE SET s1.name = 'Lan', s1.cityCode = 'HN';

MERGE (s2:Student {studentId: 'S02'})
ON CREATE SET s2.name = 'Minh', s2.cityCode = 'DN';

MERGE (s3:Student {studentId: 'S03'})
ON CREATE SET s3.name = 'Binh', s3.cityCode = 'HN';

MERGE (java:Skill {code: 'JAVA'})
ON CREATE SET java.displayName = 'Java';

MERGE (sql:Skill {code: 'SQL'})
ON CREATE SET sql.displayName = 'SQL';

MERGE (c:Course {courseId: 'C01'})
ON CREATE SET c.title = 'Java Web';
```

`MERGE` matches an existing pattern or creates a new one using the specified key. `ON CREATE SET` assigns properties only during creation; later name updates need their own rules. Use stable IDs in `MERGE` and avoid putting mutable fields like `name` or `displayName` into the identifying pattern.

### 9.3. Linking students to skills and courses to skills

```cypher
MATCH (s:Student {studentId: 'S01'}), (k:Skill {code: 'JAVA'})
MERGE (s)-[:HAS_SKILL]->(k);

MATCH (s:Student {studentId: 'S01'}), (k:Skill {code: 'SQL'})
MERGE (s)-[:HAS_SKILL]->(k);

MATCH (s:Student {studentId: 'S02'}), (k:Skill {code: 'JAVA'})
MERGE (s)-[:HAS_SKILL]->(k);

MATCH (s:Student {studentId: 'S03'}), (k:Skill {code: 'SQL'})
MERGE (s)-[:HAS_SKILL]->(k);

MATCH (c:Course {courseId: 'C01'}), (k:Skill {code: 'JAVA'})
MERGE (c)-[:REQUIRES_SKILL]->(k);
```

In this example, each Student–Skill pair has only **one logical `HAS_SKILL` relationship**. If the business needs to manage multiple skill assessments, scores at each exam, and certification outcomes with separate IDs, add an independent event/assessment model. `MERGE` on a relationship pattern does not replace all duplicate-prevention measures under concurrent write scenarios.

### 9.4. Queries demonstrating the benefit of nodes

List students who have Java:

```cypher
MATCH (k:Skill {code: 'JAVA'})<-[:HAS_SKILL]-(s:Student)
RETURN s.studentId, s.name
ORDER BY s.studentId;
```

With the sample data, the result includes `S01` and `S02`. List skills required by course `C01`:

```cypher
MATCH (c:Course {courseId: 'C01'})-[:REQUIRES_SKILL]->(k:Skill)
RETURN c.courseId, k.code, k.displayName
ORDER BY k.code;
```

With the sample data, the result contains `JAVA`. Find students who share skills with `S01`:

```cypher
MATCH (source:Student {studentId: 'S01'})-[:HAS_SKILL]->(k:Skill)
      <-[:HAS_SKILL]-(other:Student)
WHERE other.studentId <> source.studentId
RETURN other.studentId AS studentId,
       collect(DISTINCT k.code) AS sharedSkills
ORDER BY studentId;
```

The expected result is `S02` sharing `JAVA` and `S03` sharing `SQL`. Because `Skill` has its own identifier, the platform can later add hierarchical or prerequisite relationships without duplicating the skill catalog.

## 10. Identity is the prerequisite for a value to truly become an entity

If you extract skills into nodes but use the name as the key:

```text
(:Skill {name: "Java"})
(:Skill {name: "JAVA"})
(:Skill {name: "Java programming"})
```

three nodes can accidentally represent the exact same concept. If students and courses link to different nodes, relationship traversal results become fragmented.

Therefore, you must:

- Choose a stable key such as `code: "JAVA"` or `skillId`.
- Define the uniqueness scope: global or per tenant.
- Declare unique constraints when supported by the system.
- Normalize mappings from input data (names, aliases) to skill codes.
- Separate display names from IDs so renaming does not break links.

A node with an ID does not solve every data governance problem on its own: if multiple names are synonymous, you need a canonical catalog and merge policy; if a code is retired, you need a deprecation rule rather than arbitrary deletion.

Similarly, when `City` becomes a node, city codes must be sufficiently stable and well-scoped. Never use just the name `"Springfield"` or `"Hanoi"` as a globally unique identifier.

## 11. Weighing element counts and traversal cost

Extracting a property into a node changes **data access paths** and storage cost:

| Dimension | Using a property | Using nodes and relationships |
|---|---|---|
| Elements stored | Value lives on the existing node | Adds nodes and edges |
| Reading details of one Student | Reads values directly from one node | May need to traverse relationships to fetch lists |
| Filtering by value | Query by property, use index where appropriate | Find value node then traverse edges |
| Traversing to other entities sharing a value | Requires matching values across queries | Direct `Student → Value → Student` path |
| Shared catalog and metadata | Descriptive data easily duplicated | Managed centrally on the node |
| Writes/updates | Update node property | May add/remove edges, switch nodes, enforce uniqueness |
| Hierarchy/prerequisites among values | Hard to express directly | Can add edges between nodes |

### 11.1. Very high-degree nodes

A `Skill {code: 'JAVA'}` node can accumulate millions of `HAS_SKILL` edges. That is a **high-degree node**. Having a shared node does not automatically make every query fast: starting from Skill JAVA and expanding all edges to return millions of students is still very expensive.

In such cases, you must:

- Limit results and paginate appropriately.
- Combine additional filters on students or relationships.
- Avoid unbounded multi-hop traversals.
- Measure the number of relationships expanded and actual latency.
- Consider supplementary access structures if volume and access patterns demand them.

Conversely, if you only need to look up a Student by `studentId` and inspect a few properties, turning every value into a node increases cost without proportional business benefit.

### 11.2. Indexes still matter

In Neo4j, queries typically have two conceptual phases:

```text
Locate starting point            Traverse relationships
(:Skill {code: "JAVA"})  ----->  <-[:HAS_SKILL]-(:Student)
        ^
        |
  index/constraint
```

For example, a unique constraint on `Skill.code` helps quickly locate the skill node once data grows large enough. However, an index only assists **finding the starting node**; it does not guarantee that traversing millions of incident relationships afterward will be cheap.

With properties, an index on `Student.cityCode` can speed up filtering students by city. **Do not claim "nodes are faster than properties" without specifying the exact query and how many relationships/records are read.**

### 11.3. Multi-hop queries

The graph model shines when questions must step across relationships:

```text
Student --HAS_SKILL--> Skill <--REQUIRES_SKILL-- Course
Course --TAUGHT_BY--> Instructor
Instructor --MEMBER_OF--> Team
```

Yet with each hop, intermediate result sets can grow. You must account for **fan-out**, depth, and filter predicates. A semantically accurate node design may still need optimization as scale increases.

## 12. How data changes over time

An important criterion that is easy to overlook is **history and lifecycle**.

### 12.1. Simple current value: property

If you only care about a student's current status:

```text
(:Student {studentId: "S01", status: "ACTIVE"})
```

When status changes to `SUSPENDED`, the application updates the property. There is no need to create `ActiveStatus` or `SuspendedStatus` nodes unless there are complex business rules or relationships to traverse.

### 12.2. Relationship state: property on the edge

If a student holds a skill at various levels over time, you can put `since` or `level` on the current relationship:

```text
(Student S01)-[:HAS_SKILL {since: 2026-01-10, level: 3}]->(Skill JAVA)
```

This describes the **current state of the relationship**. If each evaluation needs independent history retained, overwriting `level` loses previous attempt data.

### 12.3. History as an entity: create an event node

A clearer model when traceability is required:

```text
(Student S01)-[:TOOK]->(Assessment A101)-[:FOR_SKILL]->(Skill JAVA)
                              | takenAt: 2026-01-10
                              | score: 75

(Student S01)-[:TOOK]->(Assessment A205)-[:FOR_SKILL]->(Skill JAVA)
                              | takenAt: 2026-04-15
                              | score: 92
```

Both assessments have their own `assessmentId`, allowing links to documents, graders, certificates, or appeals. Once "a value" becomes an **event that must be retrieved and linked independently**, a node makes much more sense.

## 13. Avoiding two extremes: an overly flat graph and an overly fragmented graph

### 13.1. Every relationship stored as property strings

```text
Student {
  studentId: "S01",
  skillCodes: ["JAVA", "SQL"],
  courseIds: ["C01", "C02"],
  instructorIds: ["I01"]
}
```

If the only need is displaying a profile, this structure may suffice. Yet for a query like "find instructors of courses requiring skills the student already has", the application has to join multiple ID sets manually. The data contains the links, but fails to model them as edges for direct graph traversal.

### 13.2. Every value turned into a node

```text
(Student S01)-[:HAS_NAME]->(Name "Lan")
             -[:HAS_STATUS]->(Status "ACTIVE")
             -[:JOINED_ON]->(Date "2026-01-10")
             -[:LIVES_IN]->(City "Hanoi")
```

If the application only displays name, status, and join date, the first three nodes bring no clear benefit while adding edges, constraints, write operations, and traversal steps. This style easily overcomplicates simple queries.

**Good design usually blends both:** simple descriptive values remain properties; shared objects with independent identity or relationships become nodes; interaction data sits on relationships or an event node when needed.

## 14. Decision matrix for practical scenarios

| Information | Initial preference | When to turn into a node? |
|---|---|---|
| Display name, age, created date | Property on the entity | Rarely needs a dedicated node; only if it is truly an independent domain entity |
| Status `ACTIVE`, `PENDING` | Property / enum | When states have transition rules, metadata, or special relationships managed as a separate concept |
| City code | `cityCode` property | When geographic regions, landmarks, connections, or a shared catalog are needed |
| Student skills | Simple array if display-only | When sharing a catalog, linking courses, or traversing shared/prerequisite skills |
| Product category | Property if static code and filter-only | When categories have hierarchy, dedicated properties, and many links |
| Course language | `languageCode` property | Only if language is a managed entity with its own links; does not automatically need a node |
| Course enrollment date | Property on `ENROLLED_IN` edge | When each enrollment has its own ID, events, payments, or certificates, consider an `Enrollment` node |
| Exam assessment score | Property if keeping only latest result | `Assessment` node if each attempt needs history, ID, and separate relationships |
| Access roles/permissions | Property when just a simple flag | `Role`/`Permission` nodes when checking inherited permissions, groups, and complex links |
| View counts or total clicks | Property/counter if simple metric | `ViewEvent`/`ClickEvent` nodes only when querying individual events, tracing, and linking separately |

This matrix is a **guideline**, not a rigid law. If a system mainly processes massive time-series analytics, creating a node for every single click can bloat graph element counts excessively; keep raw events in a dedicated log system and bring only necessary relationships into the graph.

## 15. Decision process for a specific attribute

Consider a piece of information `X` currently stored on node `A`. You can decide through these steps:

1. **List current and near-term queries:** do users only display/filter X, or find other objects through X?
2. **Check independence:** does X need its own ID, description, updates, permissions, or independent history?
3. **Check relationships:** does X connect to nodes of other types; are those links queried frequently?
4. **Examine cardinality and rate of change:** is X a single value or multi-valued; part of a static catalog or unboundedly generated?
5. **Determine the model:** if it only describes A and filters by value, keep X as a property. If X is a shared entity/traversal hub, create node X and an A–X relationship. If X describes an A–B interaction, consider an edge property; if the interaction has identity, consider an intermediate node.
6. **Define keys and constraints:** every new node needs a unique lookup key; avoid creating duplicate concepts with careless `CREATE` statements.
7. **Evaluate new queries:** identify starting points, indexes, hop counts, fan-out, and result sizes.
8. **Specify update paths:** when renaming, changing status, or deleting a relationship, which data must stay synchronized?

Decision example for `Student.cityCode`:

```text
Only filtering by city code?
  └─ Yes -> cityCode property + index when needed

Need to query regions containing cities or neighboring cities?
  └─ Yes -> City node + PART_OF / NEAR relationships

Need to store the address at the time of each course enrollment?
  └─ Yes -> check whether the address belongs to Enrollment,
            current Student, or a historical snapshot
```

Note that current data and historical data can diverge: if a student moves, the current city on `Student` cannot retroactively replace the address recorded when a previous course was enrolled.

## 16. Measure performance by query, not by guessing from node count

To verify whether a model serves access patterns well, use `EXPLAIN` or `PROFILE` in Neo4j.

Example with city as a property:

```cypher
PROFILE
MATCH (s:Student {cityCode: 'HN'})
RETURN s.studentId, s.name
LIMIT 20;
```

Example with Skill as a node:

```cypher
PROFILE
MATCH (k:Skill {code: 'JAVA'})<-[:HAS_SKILL]-(s:Student)
RETURN s.studentId, s.name
LIMIT 20;
```

When analyzing an execution plan, pay attention to how starting nodes are located, which index is used, intermediate row counts, number of relationships expanded, data read cost, and real latency. `LIMIT` reduces the requested output size, yet it does not always eliminate the cost of preceding sorting, aggregation, or relationship expansion steps.

Evaluating a design requires realistic volumes for **Student count, Skill count, relationships per Skill, and query frequency**. A model that is fast with 10 students does not prove it will remain fast when one skill has millions of students.

## 17. Practice exercises

### Exercise 1 — Is city a node or a property?

Application A only needs to display cities and filter the employee list by city. Application B needs to find employees in cities within the same region, locate branches connected to a city, and query travel routes between locations.

Propose a model for each application.

*Hint:* A can use `Employee.cityCode` with an index; B has clear reasons to create `City`/`Region` nodes and store geographic edges. Do not choose a node for A just because every employee has a city.

### Exercise 2 — Choosing where to store learning progress

A student enrolls in three courses and has progress of 20%, 70%, and 100%, respectively. Should `progressPercent` be placed on the `Student` node, the `Course` node, or the `ENROLLED_IN` edge?

*Hint:* this is an attribute of the **relationship between a specific student and a specific course**, so place it on `ENROLLED_IN` when each pair has only one current enrollment; if there are multiple enrollments and linked certificates, consider an `Enrollment` node.

### Exercise 3 — Write a shared-skill query

Given the following graph:

```text
S01 --HAS_SKILL--> JAVA <--HAS_SKILL-- S02
S01 --HAS_SKILL--> SQL  <--HAS_SKILL-- S03
C01 --REQUIRES_SKILL--> JAVA
```

Write a query returning students who share skills with `S01` along with the list of shared skills. You can refer to:

```cypher
MATCH (s:Student {studentId: 'S01'})-[:HAS_SKILL]->(k:Skill)
      <-[:HAS_SKILL]-(other:Student)
WHERE other.studentId <> s.studentId
RETURN other.studentId, collect(DISTINCT k.code) AS commonSkills
ORDER BY other.studentId;
```

### Exercise 4 — When is an event node needed?

A student takes the Java exam three times with scores of 55, 70, and 90. The system must issue a certificate based on the passing attempt, record the grader, and allow filing an appeal for a specific exam attempt.

Compare storing `currentScore` on Student–Skill against creating three `Assessment` nodes with independent IDs. Which approach preserves full history and allows linking a `Complaint` to the exact attempt?

### Exercise 5 — Spotting over-modeling

A graph creates `Name`, `Age`, and `ActiveStatus` nodes for every student, yet every query only reads profiles by `studentId` and filters active users. No query ever traverses from Name/Age/Status to another element.

Rewrite a simpler model, list the properties to keep on Student, and write a query filtering `active = true`.

## 18. Conclusion

Choosing **nodes vs. properties** in a graph NoSQL database is a decision about **access paths and business semantics**, not merely data formatting. Properties fit values used for display, filtering, sorting, and calculation directly on an entity. Nodes fit concepts that carry identity, are referenced by multiple entities, possess their own relationships, or act as intermediate hubs in key traversals. Attributes of an interaction usually sit on edges, while interactions with independent IDs and lifecycles can be promoted into nodes.

A balanced model neither creates a node for every scalar value nor traps every link inside ID lists or property strings. **Write down the questions the application must answer, identify starting points and traversal paths, and validate with real queries and data.** That is the basis for deciding where information belongs in a graph.
