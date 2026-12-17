# Ternary Relationships and the Risk of Losing Meaning When Splitting into Binary Relationships

In a manufacturing project management system, the statement "**supplier S1 supplies part P1 for project J1**" captures a fact binding **three objects simultaneously**. If we only record that "S1 supplies P1," "S1 collaborates on J1," and "J1 uses P1," we can lose the critical answer: **which supplier actually supplies which part for which project**.

This is the core issue of **ternary relationships** in the Entity–Relationship (**ER**) model. A ternary relationship records **an event or association involving three entities in the same context**. Arbitrarily replacing it with independent **binary relationships** can lose semantics, fail to express business constraints, or fabricate combinations that never existed.

This lesson belongs to the **Entity Modeling** chapter of the **DATABASE_FUNDAMENTALS** module. It connects to relational and non-relational models, identifiers, foreign keys, data integrity, normalization, and SQL querying: modeling relationships accurately at the conceptual level is the prerequisite for translating into tables and writing accurate queries.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish unary, binary, and ternary relationships and explain why **relationship degree** differs from **cardinality**.
2. Identify when a business fact requires **three participating roles simultaneously**.
3. Prove with concrete data that decomposing a ternary relationship into three binary relationships can generate **spurious tuples** when joined back together.
4. Understand **lossless decomposition** and the conditions that must be verified.
5. Model a ternary relationship using a **three-foreign-key junction table** with keys and constraints matching business rules.
6. Interpret cardinalities of a ternary relationship by **holding two roles fixed and examining the third role**.
7. Distinguish replacing a ternary relationship with three independent binary relationships from representing a ternary relationship via an **associative entity**.

## 2. What Is a Ternary Relationship?

The **degree (arity)** of a relationship type in the ER model is **the number of entity roles participating in a single occurrence of the relationship**.

| Relationship Degree | Meaning | Example |
|---|---|---|
| **Unary** (*recursive*) | Relationship among roles of the same entity type | Employee manages employee |
| **Binary** | Each link connects two roles | Customer places order |
| **Ternary** | Each link connects three roles simultaneously | Supplier supplies part **for a specific project** |
| **n-ary** | Each link connects n roles | Assignment involving employee, project, role, and shift if all four define one event |

"Ternary" does **not** mean one entity connects to three child entities, nor does it mean a cardinality of `1:N:M`. It specifies **the number of participants forming a single link instance**. A ternary relationship type can carry various uniqueness constraints and cardinalities.

### 2.1. Example: Supplier – Part – Project

We have three entity types:

- **Supplier**: `supplier_id`, `supplier_name`.
- **Part**: `part_id`, `part_name`.
- **Project**: `project_id`, `project_name`.

The **SuppliesToProject** relationship records that a supplier takes responsibility for supplying **a part** for **a project**. A single occurrence of the relationship is the triple:

```text
(supplier_id, part_id, project_id)
```

For instance, `(S1, P1, J1)` means **S1 supplies P1 to J1**. The value `(S1, P1, J2)` is a **different** link instance, and is not automatically true just because S1 participates in J2 or P1 is used in J2.

Attributes can be attached directly to the relationship—such as `agreed_quantity`, `unit_price`, or `delivery_deadline`—when those values belong to **that specific triple allocation**.

### 2.2. Conceptual ER Diagram

The diagram below uses a central diamond/node to illustrate three roles participating in one link; it **does not imply** the three edges are three independent binary relationship types:

```mermaid
flowchart TB
    S["SUPPLIER"] --- R{"SUPPLIES_TO_PROJECT<br/>Supplies part to project"}
    P["PART"] --- R
    J["PROJECT"] --- R
    R --- A["Link attributes:<br/>quantity, unit_price, deadline"]
```

Read the diagram as: **one relationship record** links a supplier, a part, and a project. The three roles are **three parameters of the same event**.

## 3. How Does a Ternary Relationship Differ from Three Binary Relationships?

Suppose we replace the model above with three relationship types:

1. `SupplierPart(supplier_id, part_id)`: supplier is capable of supplying or has supplied the part.
2. `SupplierProject(supplier_id, project_id)`: supplier participates in the project.
3. `PartProject(part_id, project_id)`: project needs or uses the part.

Each binary relationship expresses a **pairwise fact**. However, the three facts:

> S1 supplies P1. S1 participates in J2. J2 uses P1.

**do not imply**:

> S1 is the supplier of P1 for J2.

Perhaps **S2** is the supplier providing P1 to J2, while S1 supplies a different part on that project. Splitting the data as above loses **the three-way correlation within the same allocation**.

| Business Question | Do Three Independent Binary Relations Answer Reliably? | Does the Ternary Relation Answer? |
|---|---|---|
| Has S1 ever supplied P1 on any project? | Possibly, if `SupplierPart` means exactly that | Yes, from the set of triples |
| Does S1 participate in J2? | Possibly, if `SupplierProject` means exactly that | Yes, from the set of triples |
| Does J2 use P1? | Possibly, if `PartProject` means exactly that | Yes, from the set of triples |
| **Who supplies P1 to J2?** | **Not guaranteed**; lacks three-way correlation | Yes, directly from the stored triple |
| **Which projects does S1 supply P1 to?** | **Not guaranteed** | Yes, by filtering supplier and part together |
| **What quantity of P1 does S1 supply to J2?** | No natural place to attach context-specific values | Quantity attaches cleanly to the triple |

The takeaway depends on **relationship semantics**. If the business genuinely has three independent pairwise facts, three binary relationships are appropriate. The mistake occurs when the domain event is truly ternary yet the design assumes binary relationships can reconstruct it.

## 4. Counterexample: All Three Pairs Are True, Yet the Combined Triple Is False

This directly demonstrates the risk of **semantic loss during decomposition**.

### 4.1. Original Ternary Relation

The system confirmed **exactly three part allocations**:

| Supplier | Part | Project | Meaning |
|---|---|---|---|
| **S1** | **P1** | **J1** | S1 supplies P1 to J1 |
| **S1** | **P2** | **J2** | S1 supplies P2 to J2 |
| **S2** | **P1** | **J2** | S2 supplies P1 to J2 |

Specifically, there is **no** `(S1, P1, J2)` allocation. Project J2 receives P1 from **S2**, while S1 supplies **P2** to J2.

### 4.2. Projecting into Three Binary Relations

Dropping one column at a time and removing duplicates yields:

**Projection onto Supplier–Part:**

| Supplier | Part |
|---|---|
| S1 | P1 |
| S1 | P2 |
| S2 | P1 |

**Projection onto Supplier–Project:**

| Supplier | Project |
|---|---|
| S1 | J1 |
| S1 | J2 |
| S2 | J2 |

**Projection onto Part–Project:**

| Part | Project |
|---|---|
| P1 | J1 |
| P2 | J2 |
| P1 | J2 |

Each pair is true on its own. Yet the three pair tables **no longer know which original triple each pair came from**.

### 4.3. Joining the Three Pair Tables Can Fabricate a Nonexistent Triple

Consider `(S1, P1, J2)`:

| Pair to Check | Present in Pair Table? | Which Original Triple Produced It? |
|---|---|---|
| (S1, P1) | Yes | (S1, P1, **J1**) |
| (S1, J2) | Yes | (S1, **P2**, J2) |
| (P1, J2) | Yes | (**S2**, P1, J2) |

The three "Yes" matches come from **three different triples**. If you `JOIN` the binary tables to reconstruct the ternary relationship, the query still produces `(S1, P1, J2)`, even though there is zero evidence S1 supplies P1 to J2.

| Supplier | Part | Project | Classification |
|---|---|---|---|
| S1 | P1 | J1 | Original fact |
| S1 | P2 | J2 | Original fact |
| S2 | P1 | J2 | Original fact |
| **S1** | **P1** | **J2** | **Spurious tuple from JOIN** |

This is a **spurious tuple** generated by joining. Real-world consequences can be severe: misassigning delivery responsibility, reporting the wrong vendor, or misallocating project costs.

### 4.4. PostgreSQL Query Reproducing the Inference Bug

The query below operates on test data in CTEs without needing real tables:

```sql
WITH facts (supplier_id, part_id, project_id) AS (
    VALUES
        ('S1', 'P1', 'J1'),
        ('S1', 'P2', 'J2'),
        ('S2', 'P1', 'J2')
),
supplier_part AS (
    SELECT DISTINCT supplier_id, part_id FROM facts
),
supplier_project AS (
    SELECT DISTINCT supplier_id, project_id FROM facts
),
part_project AS (
    SELECT DISTINCT part_id, project_id FROM facts
),
reconstructed AS (
    SELECT
        sp.supplier_id,
        sp.part_id,
        sj.project_id
    FROM supplier_part AS sp
    JOIN supplier_project AS sj
      ON sj.supplier_id = sp.supplier_id
    JOIN part_project AS pj
      ON pj.part_id = sp.part_id
     AND pj.project_id = sj.project_id
)
SELECT supplier_id, part_id, project_id
FROM reconstructed
EXCEPT
SELECT supplier_id, part_id, project_id
FROM facts;
```

**Expected Output:**

```text
 supplier_id | part_id | project_id
-------------+---------+-----------
 S1          | P1      | J2
```

`EXCEPT` returns tuples present in the joined result that were **absent from the original facts**. This demonstrates that decomposing a ternary relation into pairs and joining them back **invented false information**.

### 4.5. Relational Algebra Explanation

Let the ternary relation be `R(S, P, J)`, where `S` is supplier, `P` is part, and `J` is project. Project `R` onto the three pairs:

```text
R_SP = π_(S,P)(R)
R_SJ = π_(S,J)(R)
R_PJ = π_(P,J)(R)
```

Attempting to reconstruct:

```text
R' = R_SP ⋈ R_SJ ⋈ R_PJ
```

Under **set** semantics of relations, we always have `R ⊆ R'`: every original triple produces the pairs needed to reconstruct itself. However, `R'` may contain extra spurious tuples, i.e., `R ⊂ R'`. For decomposition to be **lossless in the sense of exact reconstruction**, we must have:

```text
R = π_(S,P)(R) ⋈ π_(S,J)(R) ⋈ π_(P,J)(R)
```

That equality is a specific **join dependency** condition. It **does not hold automatically** merely because three binary relationships exist or all FKs are valid. The counterexample in Section 4.1 shows the difference.

> **Remember:** "Loss of information" here includes **losing the true correlation among objects**; a `JOIN` can **generate extra false tuples**, not necessarily fewer rows.

## 5. Cardinality in Ternary Relationships

In a binary relationship, "how many orders does a customer have?" involves only two roles. In a ternary relationship, **the cardinality of one role must be understood while holding the other two roles fixed**.

For `SuppliesToProject(S, P, J)`:

- **Hold (P, J) fixed:** a given part P for a given project J can be supplied by **how many suppliers S**?
- **Hold (S, J) fixed:** a given supplier S on a given project J can supply **how many parts P**?
- **Hold (S, P) fixed:** a given supplier S with a given part P can supply **how many projects J**?

These questions are **not equivalent** to "how many projects does a supplier work with?" or "how many parts does a project use?", because those binary questions drop one piece of context.

### 5.1. Example Rule: Each Part in Each Project Has One Supplier

Suppose the business stipulates: **for each pair `(part_id, project_id)`, at most one supplier is assigned**. In functional dependency terms:

```text
(part_id, project_id) → supplier_id
```

This **does not mean** a project has only one supplier overall, nor that a part has only one supplier across all projects. The same project can have different parts supplied by different suppliers.

In the table storing triples, this "at most one" rule can be enforced with:

```sql
UNIQUE (part_id, project_id)
```

If the participating attributes are `NOT NULL`, `UNIQUE` prevents two rows with the same `(P, J)` and different suppliers. However, it **does not require** every `(P, J)` pair to have at least one supplier; minimum-existence requirements need additional mechanisms or modeling from the obligated entity.

**Important note:** Even when the functional dependency `(P, J) → S` holds, the three binary projections **can still produce spurious tuples**, as in our counterexample above. A functional dependency alone does not guarantee the three-way join dependency.

### 5.2. Multiple Suppliers for the Same Part and Project

If project J2 can buy part P1 from both S1 and S2, both must be allowed:

```text
(S1, P1, J2)
(S2, P1, J2)
```

In that case, **do not** add `UNIQUE(part_id, project_id)` to the table. Keys and uniqueness constraints must always derive from **actual business rules**, never guessed from a diagram without asking stakeholders.

### 5.3. Mandatory and Optional Participation

A ternary relationship may allow a supplier **not yet assigned to any allocation**, or a project **with no part allocations yet**. Three `NOT NULL` FKs on an allocation row only guarantee **every created allocation row has three valid references**; they **do not** guarantee every supplier, part, or project appears at least once in the allocation table.

Enforcing minimum rules ("every active project must have at least one allocation") typically requires business-workflow checks at the right lifecycle step, transactions, and potentially constraints beyond standard FKs.

## 6. Translating a Ternary Relationship into Relational Tables

The standard approach in a relational DBMS is **one table storing each ternary link instance**, with three foreign key columns pointing to the three entity tables.

### 6.1. Diagram from ER to Relational

```mermaid
erDiagram
    SUPPLIERS ||--o{ SUPPLY_ALLOCATIONS : "allocated via"
    PARTS ||--o{ SUPPLY_ALLOCATIONS : "supplied as"
    PROJECTS ||--o{ SUPPLY_ALLOCATIONS : "receives"
    SUPPLIERS {
        varchar supplier_id PK
        text supplier_name
    }
    PARTS {
        varchar part_id PK
        text part_name
    }
    PROJECTS {
        varchar project_id PK
        text project_name
    }
    SUPPLY_ALLOCATIONS {
        varchar supplier_id PK,FK
        varchar part_id PK,FK
        varchar project_id PK,FK
        numeric agreed_quantity
        numeric unit_price
    }
```

The table diagram looks like **three binary links** from `SUPPLY_ALLOCATIONS` to the three base tables, yet with a decisive difference: **each `SUPPLY_ALLOCATIONS` row preserves the identity of a single triple**. All three FKs sit on **the same row**, preserving the correlation among supplier, part, and project.

### 6.2. PostgreSQL DDL Example

The example below creates tables in a dedicated schema for exercises. Assume `training_ternary` does not exist yet; run in a study database and avoid similar naming in production.

```sql
CREATE SCHEMA training_ternary;

CREATE TABLE training_ternary.suppliers (
    supplier_id VARCHAR(10) PRIMARY KEY,
    supplier_name TEXT NOT NULL
);

CREATE TABLE training_ternary.parts (
    part_id VARCHAR(10) PRIMARY KEY,
    part_name TEXT NOT NULL
);

CREATE TABLE training_ternary.projects (
    project_id VARCHAR(10) PRIMARY KEY,
    project_name TEXT NOT NULL
);

CREATE TABLE training_ternary.supply_allocations (
    supplier_id VARCHAR(10) NOT NULL,
    part_id VARCHAR(10) NOT NULL,
    project_id VARCHAR(10) NOT NULL,
    agreed_quantity NUMERIC(12,2) NOT NULL
        CHECK (agreed_quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL
        CHECK (unit_price >= 0),

    CONSTRAINT pk_supply_allocations
        PRIMARY KEY (supplier_id, part_id, project_id),
    CONSTRAINT fk_alloc_supplier
        FOREIGN KEY (supplier_id)
        REFERENCES training_ternary.suppliers(supplier_id),
    CONSTRAINT fk_alloc_part
        FOREIGN KEY (part_id)
        REFERENCES training_ternary.parts(part_id),
    CONSTRAINT fk_alloc_project
        FOREIGN KEY (project_id)
        REFERENCES training_ternary.projects(project_id)
);
```

In this model:

- Each FK ensures the corresponding entity **exists** in suppliers, parts, or projects.
- `NOT NULL` forces all three roles to be populated on every allocation row.
- **Composite primary key** `(supplier_id, part_id, project_id)` prevents storing duplicate triples when the business rule is **at most one consolidated allocation per triple**.
- `agreed_quantity` and `unit_price` are attributes **of that triple allocation**, not solely of supplier, part, or project.
- The FKs **do not automatically verify** whether a supplier is certified for that part or approved for that project under business workflow rules; such rules must be modeled and enforced separately.

### 6.3. Inserting Exact Triple Data

```sql
INSERT INTO training_ternary.suppliers
    (supplier_id, supplier_name)
VALUES
    ('S1', 'Supplier No. 1'),
    ('S2', 'Supplier No. 2');

INSERT INTO training_ternary.parts
    (part_id, part_name)
VALUES
    ('P1', 'Part A'),
    ('P2', 'Part B');

INSERT INTO training_ternary.projects
    (project_id, project_name)
VALUES
    ('J1', 'Project Alpha'),
    ('J2', 'Project Beta');

INSERT INTO training_ternary.supply_allocations
    (supplier_id, part_id, project_id, agreed_quantity, unit_price)
VALUES
    ('S1', 'P1', 'J1', 100, 25000),
    ('S1', 'P2', 'J2',  60, 40000),
    ('S2', 'P1', 'J2', 120, 25500);
```

With the table preserving full triples, answering "Who supplies P1 to J2?" does not need joining three inferred pair sets:

```sql
SELECT
    a.supplier_id,
    s.supplier_name,
    a.part_id,
    a.project_id,
    a.agreed_quantity
FROM training_ternary.supply_allocations AS a
JOIN training_ternary.suppliers AS s
  ON s.supplier_id = a.supplier_id
WHERE a.part_id = 'P1'
  AND a.project_id = 'J2';
```

The result is only **S2**, not S1. When part and project names are needed, `JOIN` those two tables via **the allocation row's FKs**.

### 6.4. Adding the One-Supplier-Per-(Part, Project) Rule

If the business genuinely states **each part in each project is supplied by at most one supplier**, the table can carry:

```sql
ALTER TABLE training_ternary.supply_allocations
ADD CONSTRAINT uq_alloc_part_project
UNIQUE (part_id, project_id);
```

On the three illustrative rows above, this constraint passes without conflict: `(P1, J1)`, `(P2, J2)`, and `(P1, J2)` are all distinct. However, if the business allows **multiple suppliers providing the same part to the same project**, do not add this constraint.

## 7. Identifying a Relationship Occurrence: Composite Key or Surrogate Key?

Key choice depends on **what one row represents**.

| Business Model | Example Key | Notes |
|---|---|---|
| **One consolidated allocation per triple** | PK `(supplier_id, part_id, project_id)` | Suitable if two distinct allocations for the same triple cannot exist |
| **Multiple deliveries for the same triple** | PK `delivery_id`, three FKs; plus `delivered_at` | Each delivery is a distinct event needing history |
| **A contract with multiple allocation lines** | PK `allocation_id` or composite PK with `contract_id` and line number | Clarify whether repeated triples are valid across contracts or periods |
| **One supplier per part in a project** | `UNIQUE(part_id, project_id)` with suitable PK | This is an **additional constraint** separate from triple uniqueness |

For example, if project J2 receives P1 from S2 across **three delivery shipments**, the composite key on `supply_allocations` would block storing three rows with `(S2, P1, J2)`. You can separate:

- `supply_allocations` holding **the agreement/assignment** for a triple;
- `deliveries` holding **individual shipments** with an FK pointing to **an allocation row** (via composite key or a managed allocation ID).

Or model `deliveries` with its own identifier and three FKs when each shipment is an independent ternary record. Do not add a surrogate ID merely to hide the fact that the boundary of a business event hasn't been defined yet.

## 8. Can It Be Converted to Binary Relationships Without Losing Meaning?

**Yes, if the identity of the relationship occurrence itself is preserved**, or if business rules genuinely allow decomposing into independent pairwise facts. Distinguish these two cases carefully.

### 8.1. Solution That Preserves Meaning: Associative Entity

Create entity `SupplyAllocation`, where each record has an `allocation_id` or composite key of the three roles. It can then be drawn as:

```text
Supplier 1 ---- N SupplyAllocation
Part     1 ---- N SupplyAllocation
Project  1 ---- N SupplyAllocation
```

Each `SupplyAllocation` still stores **one supplier, one part, and one project together**. Visually in ER, you draw links between the associative entity and the three base entities; semantically, **ternary information is completely preserved**.

This is fundamentally different from creating three pair tables `SupplierPart`, `SupplierProject`, `PartProject` **without a shared link identity**.

### 8.2. When Three Independent Binary Relationships Are the Right Model

Suppose the business only wants to know:

- Which suppliers are **capable of producing** which parts;
- Which suppliers are **approved to work on** which projects;
- Which projects **require** which parts.

Those are **three genuinely binary relationship types**, each expressing a different fact. There is no reason to create a ternary relationship just to hold those three independent datasets.

However, as soon as a new requirement asks "Who is **actually assigned** to supply P1 for J2?", you must add a dedicated ternary event/allocation type (or equivalent associative entity). Capability, project approval, and part demand may be **prerequisites**, yet they do not mean **actually assigned**.

### 8.3. When Lossless Decomposition Is Possible

In relational theory, if domain data and constraints **guarantee the join dependency**:

```text
R = π_SP(R) ⋈ π_SJ(R) ⋈ π_PJ(R)
```

then R can be reconstructed accurately from its three binary projections. However, this condition must be **proven from business rules and constraints**; never assume it holds simply because current sample data has not exposed a counterexample yet.

In particular, the rule **"each `(part, project)` pair has at most one supplier"** is not enough to imply that join dependency. The counterexample in Section 4 satisfies uniqueness on `(part, project)`, yet joining the three pairs still fabricates `(S1, P1, J2)`.

## 9. Constraints and Consistency in Practical Implementation

### 9.1. Three Foreign Keys Are Necessary, Not Full Semantics

On the allocation table, three FKs verify existence of supplier, part, and project. To also enforce "only approved suppliers may supply a project" or "supplier must be certified for this part," add models and rules:

- Store the binary relationship **supplier certified for part**, then use a **composite FK** from the allocation table to the certification table.
- Store binary relationships **supplier approved for project** or **project requires part**, and add corresponding constraints.
- Handle effective timing, approval statuses, and change rules if validity depends on allocation time.

These binary constraints **restrict the set of valid triples**, yet **do not prove** that any combination satisfying all three prerequisites is **an actual allocation**. Allocation records still come from an explicit business action.

### 9.2. Cardinality, Keys, and Indexes Are Distinct Decisions

- **Cardinality** describes how many times one role can participate when the other two roles are held fixed.
- **PRIMARY KEY / UNIQUE** restricts which combinations may repeat.
- **FOREIGN KEY** checks that referenced entities exist.
- **INDEX** primarily supports query and constraint-check performance, rather than defining relationship semantics.

For example, heavy queries by `(project_id, part_id)` may need an index on those two columns. PostgreSQL automatically builds an index on composite PK `(supplier_id, part_id, project_id)`, yet that column order **is not automatically optimal** for queries filtering by project and part:

```sql
CREATE INDEX idx_alloc_project_part
ON training_ternary.supply_allocations (project_id, part_id);
```

Indexes add write overhead and storage cost, so weigh data volume, query patterns, and `EXPLAIN` rather than blindly indexing every permutation of the three columns.

### 9.3. Impact on Transactions and Data Deletion

If a project is deleted while allocations still reference it, FKs need an appropriate `ON DELETE` policy. For contractual or financial data, always **evaluate history-retention requirements** before using `CASCADE`. If allocation rows must stay after a source entity is retired, consider inactive status, archiving, or historical structures rather than setting FKs to `NULL`, since a ternary row would lose a mandatory role.

In multi-user systems, update related records inside appropriate **transactions**; applications must not evaluate three separate checks prior to writing and assume nothing changed between transactions without concurrency controls.

## 10. Decision Workflow for Three-Role Relationships

Before picking an ER model and creating tables:

1. **Write a complete business sentence** naming all three objects: "Who does what with what, in what context?" If removing one role breaks the sentence's meaning, that signals a ternary relationship.
2. **Identify the unit of occurrence.** Does one row represent an assignment, a contract, a shipment, a registration, or a transaction? This decides keys and relationship attributes.
3. **Test pairwise independence.** Ask "if all three pairs hold true, is the triple guaranteed true?" If "no," do not rely on joining three binary tables to infer it.
4. **Determine conditional cardinalities.** For each role, hold **the other two roles fixed** and ask at most how many participants can appear.
5. **Choose PK, UNIQUE, FK, NOT NULL, and CHECK** to match actual rules; do not add overly strict unique constraints that reject valid business cases.
6. **Test projections/joins against counterexamples.** Test cases where one supplier supplies many parts, one part has many suppliers, and a project uses many parts.
7. **Evaluate operations and change:** authorization, event history, cross-service links, indexes for common queries, and consequences of deletes or key updates.

Simple rule: **store what happens together**, not merely pairs of objects that happened to appear near each other.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Ternary means cardinality 1:N:M." | "Ternary" means **three roles**; cardinality is a separate dimension. |
| "Three binary join tables are always equivalent to one ternary relation." | Only equivalent if link identity is preserved or a join dependency is guaranteed. |
| "If all three pairs exist, the triple must exist." | The pairs may originate from **three different link occurrences**. |
| "Splitting a ternary relation only drops a few fields." | When joined back, it can **fabricate spurious tuples**, distorting facts. |
| "FKs to three tables mean all business rules are enforced." | FKs check target existence; certifications, quantities, timing, and accountability require separate modeling. |
| "With `UNIQUE(part, project)`, three binary tables join losslessly." | A functional dependency like that is **not sufficient** to guarantee the join dependency. |
| "A three-FK junction table is three independent binary relationships." | **Each junction row preserves one complete triple**, keeping ternary semantics intact. |
| "Using a surrogate ID eliminates the need for business keys." | Rules preventing or permitting duplicate occurrences per event semantics are still needed. |
| "JOIN always reconstructs an accurate allocation." | JOIN is accurate only when joining on **actual keys and links** or when join dependency is proven. |

## 12. Applied Exercises

### Exercise 1. Identifying Relationship Degree

A university records: "**Instructor L teaches course C for class cohort K**." The university allows an instructor to teach the same course to multiple cohorts, and a cohort's course may be taught by another instructor in a different semester.

**Task:** Identify at least three roles, explain why "L teaches C," "L teaches K," and "K takes C" do not uniquely determine a valid teaching assignment, and propose a key for the assignment table considering semester.

### Exercise 2. Finding Spurious Tuples

Given relation `Assignment(employee, skill, project)`:

| Employee | Skill | Project |
|---|---|---|
| E1 | Java | A |
| E1 | SQL | B |
| E2 | Java | B |

Project the data onto the three pairs `(employee, skill)`, `(employee, project)`, `(skill, project)`, then join all three pair tables. Which extra triple appears? Explain why it is an unfounded conclusion.

### Exercise 3. SQL Design

A clinic system records "doctor prescribes medication M to patient P during visit V." A patient can visit many times; the same doctor and medication can be prescribed multiple times to the same patient.

**Task:** Identify relationship degree, choose record grain, propose PK/FKs, and explain why composite PK `(doctor_id, patient_id, medication_id)` would lose historical data.

<details>
<summary>Suggested Solutions</summary>

**Exercise 1.** Main roles are instructor, course, and class cohort. If distinct semesters/offerings must be separated, explicitly include semester or an assignment ID; independent pairs cannot determine who teaches which course to which cohort in which semester. You can use `assignment_id` as PK with FKs to instructor, course, cohort/offering, and semester; add `UNIQUE` per rules on how many assignments an instructor or class can hold. If "semester" is itself an independent role participating in the event, the true arity may exceed three; do not force every requirement to be strictly ternary.

**Exercise 2.** The spurious triple is `(E1, Java, B)`. E1 knows Java from working on A; E1 works on B using SQL; Java is used on B by E2. All three true pairs do not prove E1 uses Java on B.

**Exercise 3.** A **prescription event within a visit** must accurately link doctor, patient, medication, and visit. If a visit is a separate entity, use `prescription_id` as PK with `visit_id` FK and `medication_id` FK, where `visit_id` determines patient/doctor per business model, or store the roles alongside consistency constraints. Using `(doctor_id, patient_id, medication_id)` alone as PK blocks prescribing the same medication across different visits/times, even though those are valid events. Clarify how each prescription, dosage, date, and history are modeled before finalizing the PK.

</details>

## 13. Summary

- A **ternary relationship** represents a simultaneous association among **three entity roles**; its meaning resides in **the complete triple**.
- Three independent binary relationships normally capture only **pairwise facts**, and cannot reliably reconstruct three-way facts.
- Projecting a ternary relationship into three pairs and joining them back can generate **spurious tuples**. Lossless decomposition requires a matching join dependency, which must never be assumed by default.
- **Cardinality of a third role** is evaluated while holding **the other two roles fixed**; key and uniqueness constraints must match business rules.
- In a relational DBMS, a **junction table holding three FKs on the same row** cleanly preserves triples. Composite PKs, `UNIQUE`, and surrogate keys are chosen based on event identity.
- A ternary relationship **can be drawn via an associative entity and binary links** without losing semantics; what is forbidden is **losing the identity and correlation of the link occurrence**.

When designing databases, always test: **"Does knowing all three pairs hold true suffice to conclude this triple is true?"** If not, the model and storage schema must retain the original ternary event to prevent wrong conclusions in SQL, reports, and business operations.
