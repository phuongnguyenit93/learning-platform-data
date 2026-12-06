# N-ary relations and relational data models

In the **Relations** chapter, this lesson presents how to model relationships among multiple objects using n-ary relations. A relation does not only connect two sets; it can describe a tuple of three, four, or more components, in which the meaning of each component depends on the remaining components. This is the mathematical foundation for designing data schemas, representing events, identifying keys, and analyzing integrity constraints.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. N-ary relations help transform a real-world situation into a set of structured data tuples, from which one can reason, check consistency, and implement in a database management system.

After this lesson, learners can:

- Define an `n`-ary relation on domain sets and distinguish it from a binary relation.
- Read a data record as an ordered tuple of values belonging to specified domains.
- Model an event involving three or more types of objects using a single relation.
- Identify a relation schema, a relation instance, and constraints on data.
- Recognize keys, candidate keys, and functional dependencies at a basic level.
- Understand selection, projection, and natural join in querying or decomposing relations.
- Explain why decomposing an n-ary relation into binary relations can lose information or produce spurious tuples.
- Distinguish the mathematical relational model from some practical differences in SQL.

## 1. Review of binary relations

Given two sets `A` and `B`. A **binary relation** from `A` to `B` is a subset of the Cartesian product:

\[
R\subseteq A\times B.
\]

Each element of `R` is an ordered pair `(a,b)`, where `a ∈ A` and `b ∈ B`. If `(a,b) ∈ R`, we say `a` is related by `R` to `b`, sometimes written `aRb`.

For example, if `Students` is the set of students and `Courses` is the set of courses, the relation `EnrolledIn` may contain the pair `(s,c)` when student `s` enrolls in course `c`.

Binary relations are suitable when an event only needs to link two objects. However, there are events whose meaning is only complete when considering three or more components simultaneously. For instance, “supplier S supplies part P to project J” needs to keep the supplier, part, and project together in the same event.

## 2. N-ary relations

Given domain sets `A₁, A₂, ..., Aₙ`. An **`n`-ary relation** on those domains is a subset of the Cartesian product:

\[
R\subseteq A_1\times A_2\times\cdots\times A_n.
\]

Each element of `R` is an ordered tuple:

\[
(a_1,a_2,\ldots,a_n),\qquad a_i\in A_i.
\]

The number `n` is called the **degree** or **arity** of the relation. A binary relation is the case `n=2`; a ternary relation is the case `n=3`.

For example, the relation:

\[
Supplies\subseteq Supplier\times Part\times Project
\]

may contain the tuple `(S1, P2, J4)`, representing that supplier `S1` supplies part `P2` to project `J4`.

Each position in the tuple has a distinct role. `(S1,P2,J4)` and `(P2,S1,J4)` are not the same tuple if the domains and positions are defined in the order `Supplier`, `Part`, `Project`. Therefore, when reading an n-ary relation, one must know the exact meaning and value domain of each position.

In a data schema, we usually name attributes instead of only numbering positions. For example:

```text
Supplies(SupplierID, PartID, ProjectID)
```

A row of data corresponds to a tuple `(SupplierID, PartID, ProjectID)` belonging to the relation.

## 3. Relations, schemas, and data instances

When modeling data, it is necessary to distinguish a **relation schema** from a **relation instance**:

- A **relation schema** describes the structure: the relation name, the attributes, and their corresponding value domains.
- A **relation instance** is the set of specific tuples present at a given point in time, conforming to the schema and constraints.

For example:

```text
Enrollment(StudentID, CourseID, Term, Grade)
```

Where:

| Attribute | Illustrative value domain | Meaning |
|---|---|---|
| `StudentID` | Valid student IDs | Student participating in the enrollment |
| `CourseID` | Valid course IDs | Course being enrolled in |
| `Term` | Term code | Academic term of the enrollment |
| `Grade` | Grade values per academic regulations | Result of the enrollment |

An instance may consist of the tuples:

| StudentID | CourseID | Term | Grade |
|---|---|---|---:|
| `SV01` | `CS101` | `2026A` | 8.5 |
| `SV01` | `MA102` | `2026A` | 9.0 |
| `SV02` | `CS101` | `2026A` | 7.5 |

Each tuple represents one enrollment of a student in a course during a term together with the corresponding result. This is a 4-ary relation because each tuple has four components.

In the mathematical relational model, a relation is a **set of tuples**. Because it is a set, the order of tuples has no meaning and no two tuples are identical. The display order of rows in a database query is only guaranteed when an appropriate sorting directive is specified; it is not a mathematical property of the relation.

## 4. Why are n-ary relations needed?

An n-ary relation represents an event or constraint in which multiple roles participate simultaneously. If an event is split into multiple binary relations too early, we may lose information about which components actually go together.

For example, consider a supply operation:

> Which supplier supplies which part to which project?

A tuple `(S1, P1, J1)` answers all three questions simultaneously. Merely storing that `S1` supplies `P1`, `S1` participates in `J1`, and `P1` appears in `J1` does not necessarily prove that the triple is an actual supply event. Each pair could hold in a different transaction.

N-ary relations are especially suitable for:

- Course enrollments by student, course, and term.
- Assigning an employee to a project in a specific role.
- A supplier delivering an item to a project or location.
- A doctor performing a service for a patient at a point in time.
- A transaction consisting of an account, transaction type, asset, and timestamp.

When designing, state precisely “what single event does one tuple represent?”. If the answer simultaneously requires multiple objects and attributes of the relationship, an n-ary relation is usually the direct representation.

## 5. Modeling an n-ary relationship

A practical workflow to turn business requirements into a relation:

1. **Identify the object types:** find the participating entities, such as students, courses, and terms.
2. **Identify a single event:** describe what happens when the objects combine together, such as one course enrollment.
3. **Identify attributes of the event:** add values that belong to the relationship itself, such as enrollment date, grade, or role.
4. **Choose a domain for each attribute:** determine the type and set of valid values.
5. **Write the schema:** record the relation name and attributes in a consistent order.
6. **State the constraints:** identify keys, valid domains, uniqueness conditions, required conditions, and business rules.
7. **Check edge cases:** see whether an object can participate in multiple tuples, whether an event may not have a result yet, and whether two identical tuples can exist.

### Example: staff assignment

Suppose an employee can participate in multiple projects, a project can have multiple employees, and an employee can take on different roles across different projects. We model:

```text
Assignment(EmployeeID, ProjectID, Role)
```

A tuple `(E07, PRJ12, Reviewer)` represents that employee `E07` is assigned as a reviewer in project `PRJ12`.

The `Role` attribute belongs to the **assignment** between the employee and the project. If `Role` were placed only in the `Employee` relation, the model would force each employee to have only one general role, unable to represent different roles per project.

If business rules allow an employee to hold multiple roles simultaneously in the same project, the key may need to include all three attributes `(EmployeeID, ProjectID, Role)`. If business rules stipulate that each employee has only one role in a project, `(EmployeeID, ProjectID)` can be the key. Key selection depends on business rules and cannot be determined from attribute names alone.

## 6. Constraints on n-ary relations

A relation schema does not only specify the number and types of attributes. It can also include **integrity constraints** to determine which instances are considered valid.

### 6.1. Domain constraints

Each component of a tuple must belong to its specified domain:

\[
R\subseteq A_1\times A_2\times\cdots\times A_n.
\]

For example, `Grade` must belong to the grade domain allowed by regulations; `Term` must be a valid term code. A tuple with a valid `StudentID` but an out-of-domain `Grade` is still invalid.

### 6.2. Key constraints

A set of attributes `K` is a **superkey** if no two distinct tuples in a valid instance have the same values on all attributes in `K`. In other words, the values of `K` uniquely determine a tuple.

A **candidate key** is a minimal superkey: no attribute can be removed while still preserving the superkey property.

For the relation `Enrollment(StudentID, CourseID, Term, Grade)`, if the business rule states that a student has at most one enrollment for a course in a term, then:

\[
(StudentID, CourseID, Term)
\]

is a superkey. It is a candidate key if no proper subset of the triple also uniquely determines a tuple. If retaking a course multiple times within the same term or storing multiple attempts is permitted, an attempt-distinguishing attribute or an enrollment ID must be added to the schema/key.

### 6.3. Functional dependencies

For sets of attributes `X` and `Y`, the functional dependency:

\[
X\to Y
\]

means that in every valid instance, if two tuples have the same values on all attributes in `X`, they must also have the same values on all attributes in `Y`.

If `X` is a key, `X` determines all attributes of the relation. However, a functional dependency may determine only a subset of attributes and does not necessarily make `X` a key.

For example, in `Enrollment`, if business rules guarantee that each triple `(StudentID, CourseID, Term)` determines one `Grade`, we have:

\[
StudentID,CourseID,Term\to Grade.
\]

This dependency describes a rule of the data, not a calculation performed on each row. It must hold for every instance permitted by the business rules.

### 6.4. Referential constraints

If `StudentID` references the set of registered students in the system, every non-null value in this attribute must correspond to an existing student. Similarly, `CourseID` must reference a valid course.

In relational databases, these constraints are typically implemented using foreign keys. At the modeling level, they ensure that a tuple in an n-ary relation does not reference an object that does not exist in the related entity relations.

## 7. Keys and attributes of a relationship

A common design mistake is placing an attribute of a **relationship** into an individual entity. One must ask which object(s) that attribute depends on.

For example, `Role` in `Assignment(EmployeeID, ProjectID, Role)` depends on the employee-project pair according to business rules. An employee can be a `Developer` in one project and a `Reviewer` in another project. If `Role` is placed in `Employee`, the model will not express variations per assignment.

One way to check is to ask:

- If the employee is held fixed while the project changes, can the attribute value change?
- If the project is held fixed while the employee changes, can the attribute value change?
- Does the attribute describe the entity itself or an event between entities?

If the attribute only has meaning when multiple participating objects are known simultaneously, it usually belongs to the n-ary linking relation.

## 8. Selection, projection, and join

Relational algebra provides operations to query and transform relations. For n-ary relations, these operations operate on tuples and attributes.

### 8.1. Selection

The selection `σ_condition(R)` retains the tuples of `R` that satisfy the condition:

\[
\sigma_{Term='2026A'}(Enrollment)
\]

returns the enrollments belonging to term `2026A`. Selection preserves the attributes and arity of the relation, though it may reduce the number of tuples.

### 8.2. Projection

The projection `π_attributes(R)` retains the specified attributes:

\[
\pi_{StudentID,CourseID}(Enrollment)
\]

returns the student-course pairs. Under the set-based relational model, duplicate tuples after dropping attributes will appear only once.

Projection can lose information. After dropping `Term`, we no longer know which term a student-course pair belongs to. Therefore, one must check whether the dropped attributes are needed for later queries or constraints.

### 8.3. Natural join

Natural join matches tuples from two relations when attributes with the same name have equal values, and then combines the remaining attributes.

For example:

```text
Student(StudentID, StudentName)
Enrollment(StudentID, CourseID, Term, Grade)
```

Natural join on `StudentID` allows combining student information with their enrollments. Structurally, the join produces a new relation containing the attributes of both relations, merging the common joining attribute.

When implementing, join conditions should be stated explicitly. If two attributes share the same name but do not share the same meaning, natural join should not automatically match them; rename them or use an explicit join condition.

## 9. Decomposing n-ary relations and the risk of spurious tuples

Sometimes we want to split an n-ary relation into smaller relations to organize data. This splitting is called **relation decomposition**. A good decomposition must guarantee that the original relation can be recovered accurately by joining, while preserving important constraints.

If we only store the binary relations projected from a ternary relation, we may lose information about the original triples.

### Example: a ternary relation cannot always be replaced by three binary relations

Consider the relation:

\[
R(Supplier,Part,Project)
\]

with the instance:

| Supplier | Part | Project |
|---|---|---|
| `S1` | `P1` | `J1` |
| `S1` | `P2` | `J2` |
| `S2` | `P1` | `J2` |
| `S2` | `P2` | `J1` |

Take the pairwise projections:

\[
R_{SP}=\pi_{Supplier,Part}(R),
\]

\[
R_{SJ}=\pi_{Supplier,Project}(R),
\]

\[
R_{PJ}=\pi_{Part,Project}(R).
\]

In this example, each projection contains all four possible pairs combining the two values of the two attributes. When natural-joining all three projections, the tuple `(S1,P1,J2)` appears because:

- `(S1,P1)` is in `R_SP`.
- `(S1,J2)` is in `R_SJ`.
- `(P1,J2)` is in `R_PJ`.

However, `(S1,P1,J2)` is not in the original relation `R`. This is a **spurious tuple**: a tuple generated when joining decomposed relations that does not correspond to any event in the original data.

Therefore, individual binary projections are not always sufficient to recover a ternary relation. A decomposition must be checked for the **lossless join** property with respect to the given schema and constraints.

## 10. Lossless decomposition and dependency preservation

A decomposition of `R` into smaller schemas is called **lossless** if, for every valid instance of `R`, the natural join of the projections onto the sub-schemas recovers the exact original instance, without losing tuples and without generating spurious tuples.

For a decomposition into two schemas `R₁` and `R₂`, we usually check a condition based on the attribute intersection and functional dependencies. A familiar sufficient condition is that the intersection `R₁ ∩ R₂` determines all attributes of `R₁` or all attributes of `R₂` under the closure of functional dependencies (that is, the intersection is a superkey of at least one sub-schema). When this condition holds, the two-way decomposition is lossless.

Another criterion is **dependency preservation**: the original functional dependencies can be checked by examining the sub-relations without having to join all of them back together. A decomposition may be lossless without preserving every dependency directly; conversely, dependency preservation alone does not guarantee losslessness.

When designing a schema, both goals should be weighed:

- Losslessness: joining the sub-relations must accurately recover the original data.
- Dependency preservation: necessary constraints can still be checked within the sub-relations.

One should not decompose merely to give each table fewer columns. It must be based on keys, functional dependencies, business meaning, and checking the recovery join.

## 11. Mathematical relations and tables in SQL

The theoretical relational model views a relation as a set of tuples. In practical SQL, there are several differences to note:

| Mathematical relational model | Common behavior in SQL |
|---|---|
| A relation is a set, with no duplicate tuples | Queries can return duplicate rows if `DISTINCT` is not used |
| Tuples have no order | Results have no guaranteed order without `ORDER BY` |
| Each attribute has a value from a specified domain | SQL can use `NULL` to represent missing or unknown values |
| Truth comparisons follow classical logic | Conditions with `NULL` can produce `UNKNOWN` in SQL’s three-valued logic |

A primary key in SQL usually determines both uniqueness and disallows `NULL` on the key columns. Foreign keys express referential constraints between relations. However, having a primary key does not automatically describe all business constraints; `CHECK`, `UNIQUE`, foreign keys, or appropriate checking mechanisms must be added.

Example implementation schema:

```sql
CREATE TABLE Enrollment (
    StudentID VARCHAR(20) NOT NULL,
    CourseID  VARCHAR(20) NOT NULL,
    Term      VARCHAR(12) NOT NULL,
    Grade     DECIMAL(4, 2),
    PRIMARY KEY (StudentID, CourseID, Term),
    FOREIGN KEY (StudentID) REFERENCES Student(StudentID),
    FOREIGN KEY (CourseID) REFERENCES Course(CourseID)
);
```

The composite primary key here reflects the business assumption that each student has at most one enrollment record for a course in a term. If the actual rule differs, the schema and key must be adjusted accordingly. `Grade` is allowed to be `NULL` in the example because a grade may not have been recorded yet; this is a design choice, not a mandatory property of mathematical relations.

## 12. Common mistakes when modeling n-ary relations

| Mistake | Consequence | Remedy |
|---|---|---|
| Storing only pairs of objects even though the event depends on three objects | Loses information about actual combinations | Represent the event with an n-ary relation |
| Placing a relationship attribute into a separate entity | Cannot represent values that vary per link | Place the attribute in the appropriate linking relation |
| Choosing keys based only on sample data | May fail to guarantee uniqueness when new data arrives | Derive keys from business rules and functional dependencies |
| Splitting relations without checking the natural join | May lose tuples or generate spurious tuples | Verify the lossless-join property of the decomposition |
| Confusing schema with instance | Treats current values as fixed structural rules | Separate attribute structure from concrete data tuples |
| Assuming SQL tables inherently have set semantics | May overlook duplicate rows, ordering, and `NULL` | Explicitly specify keys, `DISTINCT`, `ORDER BY`, and missing-value handling |
| Using natural join on identically named attributes with different meanings | Creates wrong join conditions | Rename attributes or specify explicit join conditions |

## 13. Workflow for designing and checking n-ary relations

When turning a business requirement into a data model, carry out:

1. **Identify the event:** write a single sentence describing what one tuple represents.
2. **List the participating roles:** identify the object types and value domain of each position.
3. **Identify event attributes:** distinguish attributes of an entity from attributes of the relationship.
4. **Establish the key:** explicitly write which combination of attributes uniquely identifies an event, based on business rules.
5. **State the constraints:** domain, referential, uniqueness, functional dependencies, and business conditions.
6. **Check required queries:** verify whether selection, projection, and join retain all necessary information.
7. **Evaluate decomposition:** if splitting relations, check losslessness and dependency preservation.
8. **Align with the DBMS:** decide how to represent keys, missing values, duplicate rows, and result ordering in SQL.

Before finalizing, ask yourself:

- Does one tuple completely describe a single event?
- Does each position have a clear domain and meaning?
- Which attributes describe the relationship rather than describing a single entity?
- Is the key valid according to business rules in all cases?
- Could decomposition generate combinations that do not exist in the original data?
- Does the SQL model clearly handle `NULL`, duplicates, and references?

## 14. Key takeaways

- An `n`-ary relation is a subset of the Cartesian product `A₁ × ... × Aₙ`; each tuple has exactly `n` components in a specified order.
- An n-ary relation represents an event whose meaning depends simultaneously on multiple objects and attributes of the relationship.
- A schema describes the structure, while an instance is the set of specific data tuples conforming to that structure.
- Keys, functional dependencies, domain constraints, and referential constraints determine which instances are valid.
- Selection filters tuples, projection chooses attributes, and join combines information from multiple relations.
- Relation decomposition must be checked for losslessness to avoid losing information or creating spurious tuples.
- The mathematical relational model is set-based; SQL can differ regarding duplicate rows, ordering, and `NULL` values.
