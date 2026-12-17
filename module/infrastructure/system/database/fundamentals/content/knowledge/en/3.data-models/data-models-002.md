# Hierarchical, Network, and Object-Oriented Models: Overview

When building a database, the first question is not "which SQL statement should we use?" but rather **what units is data represented as, how do those units relate to one another, and how does the program navigate to the data?** Those questions fall within the scope of the **data model**.

Beyond the familiar relational model with tables, rows, columns, and keys, the history of database management systems (DBMS) also includes the **hierarchical model**, the **network model**, and the **object-oriented model**. These three models clearly illustrate different approaches to solving the same need: storing, organizing, searching, and updating related data.

After this lesson, you will be able to:

- Recognize the characteristic structures of the hierarchical, network, and object-oriented models.
- Represent the same problem using a tree, a network of records, and objects with reference relationships.
- Explain why one-to-many and many-to-many relationships affect model selection.
- Compare navigation, updates, integrity enforcement, and application evolution across the three models.
- Distinguish the traditional network model from graph databases, and object-oriented databases from ORM libraries.

## 1. Running Scenario: Academic Management System

Suppose a university manages **faculties (departments)**, **courses**, **course sections** opened per semester, **students**, and **course enrollments**.

- Each course belongs to one responsible faculty.
- A course can have multiple course sections across different semesters.
- A student can enroll in multiple course sections; a section has multiple students.
- Each enrollment has an enrollment date, a status, and a grade (if completed).

The difficulty lies in the **many-to-many** relationship between students and course sections, alongside needing to manage separate state for each enrollment. We will use this exact problem to see the strengths and weaknesses of each model.

First, distinguish three concepts:

| Term | Meaning | Example |
|---|---|---|
| **Entity / Business object** | What needs to be described in the system | Student, course, course section. |
| **Relationship** | Connection between entities | A student enrolls in a course section. |
| **Record / Instance** | A concrete stored case | Student `SV001`, section `CSDL-01` semester 1. |

A **data model** defines how these units are represented and linked. It differs from a **schema**: the model is the general approach, while the schema is the concrete design applied to a specific system. This lesson focuses on logical-level data organization models; how data is physically placed on disk pages or in memory depends on the DBMS.

## 2. Hierarchical Data Model

### 2.1. Tree Structure: From Parent to Child

The hierarchical model organizes records into a **tree**. A record at a higher level acts as a **parent**; a record at a lower level is a **child**. In the classic hierarchical form, **each child record has exactly one parent record**; the root record has no parent. One parent can have many children, so the model naturally expresses **one-to-many (1:N)** relationships.

For example, consider the faculty and course branch:

```mermaid
flowchart TD
    R["University"] --> F1["Faculty of Information Technology"]
    R --> F2["Faculty of Economics"]
    F1 --> C1["Course: Databases"]
    F1 --> C2["Course: Data Structures"]
    F2 --> C3["Course: Microeconomics"]
    C1 --> S1["Section CSDL-01"]
    C1 --> S2["Section CSDL-02"]
    C2 --> S3["Section CTDL-01"]
```

To find section `CSDL-02`, a program can follow the path **University → Faculty of Information Technology → Course: Databases → Section CSDL-02**. Finding data by stepping from a known record along links is called **navigational access**.

The hierarchical model appeared in the earliest DBMSs; **IBM IMS** is a well-known example. Some long-standing enterprise systems still run on such platforms. Tree structures are also very common in modern systems, but **having a tree structure in an application does not mean the application uses a classic hierarchical DBMS**.

### 2.2. When Data Truly Has a Natural Single Path

The hierarchical model is intuitive for data with clear parent–child relationships, such as:

- Organizational directory: company → department → team.
- Content structure: course → chapter → lesson, if each lesson belongs to only one chapter.
- Product catalog: category → subcategory → item type, when each item has only one parent.

For operations that frequently go from parent down to child, fixed access paths can be very convenient. Developers clearly understand the path used to retrieve data. However, this advantage depends on whether reality matches a tree and whether queries primarily follow that path.

### 2.3. Limitations When Multiple Parents or Cross-Links Appear

In the academic management problem, **student `SV001` enrolls in both `CSDL-01` and `CTDL-01`**. If students are placed directly as children of course sections, the same student must appear under two branches:

```text
University
├── Faculty of IT
│   ├── Course: Databases
│   │   └── Section CSDL-01
│   │       └── Student SV001
│   └── Course: Data Structures
│       └── Section CTDL-01
│           └── Student SV001  (duplicated)
```

If the two locations contain **two independent copies** of the student's name, email, and status, changing the email in one place while forgetting the other causes **data inconsistency**. A system can avoid duplicating information using reference mechanisms or auxiliary data organization, but navigation and link management then become more complex.

Another challenge is **changing the tree structure**. When a course is moved to a different faculty, data organization and access paths may have to change. A query such as "list all sections `SV001` is currently taking" may need to traverse many branches if the data is organized primarily by faculty and course.

> Key rule: the hierarchical model works well when each record has **one natural parent** and the application primarily traverses **top-down**. It is less convenient when many objects need cross-links or when access paths change frequently.

## 3. Network Data Model

### 3.1. From a Tree to a Network of Linked Records

The traditional network model evolved to describe relationships more complex than a tree. Data can still be organized into **records**, but records participate in **multiple links**. A record can be reached from different relationship branches instead of being forced to have only one parent across the entire system.

A classic representation is the model proposed by **CODASYL/DBTG**, using **record types** and **set types**. For each set under this approach, there is an **owner** record linked to multiple **member** records; a member can participate in other sets. Thus, data can form a network of access paths.

To represent students enrolling in course sections, we add an **Enrollment** record with attributes such as enrollment timestamp and grade. Each enrollment connects to **one student** and **one course section** through two owner–member link types:

```mermaid
flowchart LR
    ST1["Student SV001"] -->|"enrolls"| E1["Enrollment DK001"]
    ST1 -->|"enrolls"| E2["Enrollment DK002"]
    ST2["Student SV002"] -->|"enrolls"| E3["Enrollment DK003"]
    CL1["Section CSDL-01"] -->|"has enrollment"| E1
    CL1 -->|"has enrollment"| E3
    CL2["Section CTDL-01"] -->|"has enrollment"| E2
```

In the diagram, `DK001` is linked from both `SV001` and `CSDL-01` via **two different relationship types**. This is a conceptual diagram for clarity; specific syntax for defining sets, pointers, and membership rules depends on the network DBMS. The **many-to-many (N:M)** relationship between students and sections is expressed through multiple enrollment records, each representing one link instance with its own data.

### 3.2. Reading and Updating Along Link Paths

In a traditional network DBMS, a program can move from a known record to the owner or members in a relationship. For example, to retrieve `SV001`'s list of sections:

1. Locate student record `SV001`.
2. Step through the enrollments owned by that student.
3. From each enrollment, follow the link to the related course section.
4. Read the section name, schedule, enrollment status, or other needed attributes.

```text
SV001
  ├── DK001 ──> CSDL-01
  └── DK002 ──> CTDL-01
```

This is a **conceptual navigation algorithm**, not a standard query syntax shared across all network DBMSs. Traditional CODASYL systems have their own record-manipulation commands and cursor state. Meanwhile, modern relational DBMSs can express a similar requirement with a `JOIN` query based on join conditions, rather than requiring the program to spell out each link-following step.

When a student enrolls in an additional section, the system must create a new enrollment record and establish full links to both the student and the section. If an update misses a link or violates membership conditions, the data network can lose correctness. **The network model solves representing multi-directional relationships, but increases the burden of managing links and operation ordering.**

### 3.3. Strengths and Limitations

| Strengths | Trade-offs to Consider |
|---|---|
| Expresses multiple types of connections between records. | Must design and maintain relationships and navigation paths. |
| Efficient for operations with known paths between records. | New queries may require changing network traversal logic in code. |
| Can access records across multiple link contexts. | More coupled to access structures and how the DBMS stores and manages links. |
| Fits some long-standing enterprise systems with stable designs. | Costs of schema changes, migration, and maintaining specialized skills can be high. |

**Note on naming:** "network model" here means the **network data model** in DBMS history. It does **not** mean a database running over a computer network, nor is it **identical** to a modern **graph database**. A graph database can store nodes, edges, and properties and support dedicated graph-traversal queries; even though both represent multi-directional relationships, modeling style, query languages, and implementations are not necessarily like CODASYL.

## 4. Object-Oriented Data Model

### 4.1. Data as Objects with Identity

In object-oriented programming, we commonly work with **classes** and **objects**. The object-oriented data model takes a similar view: an object has **state** (attributes), **identity**, and can be described alongside **behavior/methods**. These objects can link to one another using **object references**.

An **object-oriented database management system (OODBMS)** is designed to store and retrieve persistent objects across program runs, often preserving reference relationships among them. Representative characteristics of the model include:

- **Object identity (OID):** two distinct objects remain two separate objects even when they have identical attribute values. OID should not be confused with a display name or mutable business code.
- **Encapsulation:** objects represent data together with meaningful operations; how a DBMS stores or executes methods depends on the product, and not every OODBMS executes methods inside the DBMS.
- **Inheritance:** can represent superclass–subclass relationships and reuse attributes/behavior in systems that support this feature.
- **References and nested structures:** an object can reference or contain other objects, helping express complex business structures.
- **Persistence:** an object's state outlives the lifecycle of an application process when saved/committed properly.

### 4.2. Example: Classes and Objects in the Academic System

```mermaid
classDiagram
    class Student {
        +studentCode: String
        +fullName: String
    }
    class Course {
        +courseCode: String
        +title: String
    }
    class Section {
        +sectionCode: String
        +semester: String
        +capacity: Integer
        +isFull(): Boolean
    }
    class Enrollment {
        +enrolledAt: DateTime
        +status: String
        +grade: Decimal
    }
    Course "1" --> "0..*" Section : opens
    Student "1" --> "0..*" Enrollment : has
    Section "1" --> "0..*" Enrollment : receives
```

The diagram shows an `Enrollment` object holding references to `Student` and `Section`. We can picture pseudocode usage like this:

```text
student = database.findStudentByCode("SV001")
for enrollment in student.enrollments:
    print(enrollment.section.sectionCode, enrollment.status)
```

**This is pseudocode illustrating object-based access**, not a standard API or syntax common to every OODBMS. Depending on the product, queries may use an object query language, proprietary APIs, or other forms. When an object is modified, the application still must perform save and transaction operations as required by the management system.

### 4.3. Example of Inheritance, Behavior, and Business Rules

Suppose the system has two user groups, `Student` and `Lecturer`. We can model them both inheriting from a `Person` class, with `Student` having functionality to view enrollments and `Lecturer` having functionality to manage assigned sections. This can help express business logic aligned with the software's class structure.

```mermaid
classDiagram
    class Person {
        +id: String
        +fullName: String
    }
    class Student {
        +studentCode: String
        +listEnrollments()
    }
    class Lecturer {
        +employeeCode: String
        +listAssignedSections()
    }
    Person <|-- Student
    Person <|-- Lecturer
```

However, **defining an `isFull()` method does not automatically prevent two concurrent enrollments from exceeding capacity**. If the application reads `capacity = 30`, sees 29 enrolled, and two requests both add an enrollment, the rule can be violated without transactions and concurrency control. The object-oriented model organizes data and behavior; write consistency still requires appropriate mechanisms in the DBMS and application code.

### 4.4. Strengths and Limitations

**Strengths:**

- Close to how object-oriented applications represent business entities.
- Conveniently expresses complex object structures, references, and inheritance when supported by the DBMS.
- Can reduce some translation work between program objects and storage structures.

**Limitations:**

- There is no completely unified query language or interaction mechanism across all OODBMSs; skills and tools depend on the product.
- Ad-hoc aggregate queries across arbitrary combinations, reporting, and data integration can be less convenient than in relational systems or analytic warehouses, depending on the specific system.
- Evaluating changes to classes, object structures, versioning, and long-term data persistence requires careful planning.
- Properties such as transactions, indexes, access control, backups, and scalability must be verified **on the actual DBMS product**, not inferred solely from the model name.

### 4.5. Distinguishing OODBMS, ORM, and Object–Relational DBMS

These three concepts are easily confused:

| Concept | Where Is Data Stored? | Distinguishing Point |
|---|---|---|
| **OODBMS** | A management system whose model stores and manages persistent objects. | References, identity, and object structure are part of the data management model. |
| **ORM (Object–Relational Mapping)** | Typically in a **relational DBMS** with tables and keys. | A library mapping program objects/classes to rows and tables; an ORM does not turn a relational DBMS into an OODBMS. |
| **Object–relational DBMS** | A relational foundation extended with certain object types or features. | Combines relational characteristics with system-specific type/complex extensions; not synonymous with a pure OODBMS. |

For example, if a developer creates a `Student` class in Java and uses an ORM to map it to PostgreSQL's `students` table, the application **has object-oriented code, yet the database still relies on the relational model**. Similarly, storing JSON containing student data in a document database does not automatically create an OODBMS with OIDs and object semantics as described above.

## 5. Placing the Three Models Side by Side

### 5.1. Representing the Same Problem: "Students Enrolling in Multiple Sections"

| Perspective | Hierarchical | Traditional Network | Object-Oriented |
|---|---|---|---|
| **Prominent data unit** | Records in a parent–child tree. | Records and owner–member links/sets. | Objects with identity, attributes, and references. |
| **How relationships are expressed** | Parent–child path; each child has one parent in the classic tree. | A record can participate in multiple link types, forming a network. | Links or collections of references between objects. |
| **Many-to-many relationships** | Unnatural; often requires reorganization, references, or data duplication. | Can be expressed via junction records and multiple owner–member relationships. | Can be modeled with reference collections or an `Enrollment` object holding relationship attributes. |
| **Data access** | Usually follows paths from root/parent down to children. | Usually traverses along defined link paths. | Via object references and system-supported APIs/query languages. |
| **Advantages** | Clear structure, fits tree data and branch-based access. | More flexible than a tree for links across multiple record groups. | Close to the class/object model of object-oriented applications. |
| **Primary trade-off** | Hard to express cross-links and change access paths. | Link complexity and coupling to traversal paths. | Differences across systems, schema evolution, and platform-dependent query/integration capabilities. |

An intuitive mental picture uses three analogies:

```text
HIERARCHICAL:    Folder tree            -> step through parent/child levels.
NETWORK:         Link map               -> follow multiple relationships between records.
OBJECT-ORIENTED: Object collection      -> access attributes and references.
```

This is an **analogy for understanding the idea**, not a description of physical disk storage. For instance, an object might be written as multiple data blocks, and a relational system can also provide tools for traversing trees or graphs.

### 5.2. Comparison with the Relational Model

In the relational model, the enrollment problem is commonly expressed as `students`, `sections`, and `enrollments` tables; `enrollments` holds foreign keys pointing to the other two tables. To retrieve the sections a student has enrolled in, one can describe **the desired result** in SQL:

```sql
SELECT se.section_code, en.status
FROM students AS st
JOIN enrollments AS en ON en.student_id = st.student_id
JOIN sections AS se ON se.section_id = en.section_id
WHERE st.student_code = :student_code;
```

This is an illustrative SQL query assuming the tables and columns exist. What matters is not the `JOIN` syntax, but **the difference in access style**: in the traditional network model, a program typically specifies the navigation path; in relational SQL, the query states the join condition and the DBMS chooses the execution plan. Of course, relational systems still require keys, constraints, indexes, and sound query design to ensure correctness and speed.

One should not rank "modern models are always better than old models" merely by age. Long-standing hierarchical or network systems can still process stable workloads with adequate performance. Conversely, when developing new applications, one must consider query capabilities, tooling, team skills, ecosystem integration, and long-term operational cost.

## 6. How Does a Data Model Affect Foundational Database Concerns?

The three models describe **structure and data perspective**; foundational DBMS requirements still need to be addressed independently to varying degrees.

### 6.1. Storage and Integrity

- In the **hierarchical** model, the system must preserve parent–child relationships, avoid "orphaning" child records, and control moving/deleting entire branches.
- In the **network** model, owner–member links must be preserved and link records must not reference invalid objects.
- In the **object-oriented** model, object identity, object references, object lifecycles, and multi-object business rules must be handled.

In all three models, **integrity rules** such as "each student cannot enroll twice in the same section under the same enrollment type" must be clearly defined and protected by mechanisms that actually take effect. No model automatically understands every business rule from the shape of data alone.

### 6.2. Queries, Indexes, and Performance

A fixed access path can be very fast if it matches frequent needs, but awkward when many new report types are required. Indexes, pointer structures, or caches all carry write maintenance costs. For each model, you need to know what the application typically does:

1. Which object does it start from (student, section, or faculty)?
2. Which relationship types does it follow and across how many hops?
3. Does it fetch one record, an entire branch, or aggregate across millions of records?
4. How many read/write operations and concurrent requests occur?

You cannot deduce that a hierarchical DBMS is definitely faster than a relational DBMS, or that an OODBMS is definitely faster than an ORM, solely from the model name. Performance depends on **implementation, access structures, data size, and actual query patterns**.

### 6.3. Updates, Transactions, and Concurrency

If a course section has only one seat left, two students might enroll at the same time. Whether information is stored as records in a tree, a link network, or objects, the system needs **consistent checking and updating** so it does not accept more than the seat capacity.

A correct workflow typically checks capacity constraints, creates the enrollment, and updates the count within a transaction or equivalent mechanism supported by the DBMS, while handling contention and mid-flight errors. **Atomicity, isolation, and durability must be evaluated by the transaction capabilities of the specific DBMS product**, not assumed from using "objects" or "links" avoiding concurrency bugs.

### 6.4. Sharing, Access Control, and Operations

Screens for students, lecturers, and academic administrators may need to view different parts of the same system. When choosing a DBMS, beyond the data model you must consider:

- **Access control:** who can look up grades, who can change course status, who can manage enrollment rosters?
- **Connectivity and integration:** does the application have suitable drivers, APIs, import/export tools, and synchronization mechanisms?
- **Backup and recovery:** can both data state and links be restored after an incident?
- **Schema changes:** how do adding new entity types, attributes, or relationships affect application code and existing data?
- **Maintainability:** does the team have sufficient tools to observe errors, trace queries, inspect data, and upgrade the system?

## 7. Choosing a Modeling Approach from Problem Characteristics

Start from **relationships in the business domain** and **dominant access operations**, then choose tools.

| Problem Characteristic | Approach Worth Considering | Reason |
|---|---|---|
| Content has a stable hierarchy, mainly traversed by branch | Hierarchical structure; can be implemented with many modern DBMS types | Clear parent–child relationships, intuitive paths. |
| Many links between records and the application has stable navigation paths | Traditional network model in the context of systems already using it | Supports multi-directional links, though tooling and maintenance cost must be weighed. |
| Data has complex object structures, application centers on object identity and references | Object-oriented model or object-friendly tooling | Can align closely with software structure; check queries, transactions, and integration. |
| Many constraints, relationships, and flexible reporting queries | Relational model is also an option to compare | Keys, constraints, SQL, and data combination support many business patterns. |
| Data has flexible structure, typically read per document | Document model may fit | Each document can hold some nested structures, though cross-links still need design. |

This table is **not a rule for choosing a DBMS from a single indicator**. A university system may use a relational DBMS as its primary data source, store a tree-shaped curriculum structure, and simultaneously use object classes in the application. There is no contradiction: **the data model at the storage layer and the object model in program code can differ**.

## 8. Knowledge Check

**Scenario 1.** A lesson catalog has the structure `Course → Chapter → Lesson`, where each lesson belongs to only one chapter. Which data structure is easiest to express conceptually?

**Hint:** a hierarchical tree. However, this is not enough to assert that a hierarchical DBMS must be chosen; relational or document DBMSs can also store trees.

**Scenario 2.** A lesson is shared across three chapters, and editors want to update content once so all three places update together. Why does a pure tree model cause difficulty?

**Hint:** each child record has one parent; duplicating content under three branches risks inconsistency. A reference/sharing mechanism or a model allowing multi-directional links is needed.

**Scenario 3.** In the academic system, an enrollment involves both a student and a course section, and has a `grade` attribute. Why should `Enrollment` be represented as its own data unit?

**Hint:** the enrollment relationship carries its own information, not just a connecting line. A link record in the network model, an `Enrollment` object in the object-oriented model, or a junction table in the relational model can all represent this information.

**Scenario 4.** A Java application has `Course` and `Student` classes and uses an ORM to store them in SQL tables. Has the application used an OODBMS?

**Hint:** no. An ORM maps objects in code to a relational DBMS; the DBMS storage model remains the relational model.

**Scenario 5.** Two enrollment requests for the last seat in a course section arrive at the same time. If the `Section` class has an `isFull()` method, does that guarantee no over-enrollment beyond capacity?

**Hint:** not yet. Concurrent changes must be controlled within an appropriate transaction/synchronization mechanism, even when application code is written in an object-oriented style.

## Summary

The **hierarchical model** organizes data into a parent–child tree and works well when each element has a single natural position in a hierarchy. The **network model** lets records participate in multiple relationships, handling more complex links while requiring clear understanding of navigation paths and link management. The **object-oriented model** views data as objects with identity, state, references, and potentially behavior, helping express business structures close to object-oriented programming.

When evaluating a data model, ask four questions simultaneously: **how is data organized, along what paths is it accessed, how is it updated under concurrent operations, and to what extent can the management system protect and operate the data?** Answering these questions forms the foundation for studying relational and non-relational models, keys, normalization, SQL, transactions, indexes, and DBMS selection for each system.
