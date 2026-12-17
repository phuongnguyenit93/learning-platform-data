# Join Dependencies and Introduction to Fifth Normal Form (5NF)

Suppose an enterprise manages **suppliers**, **parts**, and **projects**. A supplier can supply certain parts and is approved to participate in certain projects; each project needs certain parts. The enterprise wants to find **(supplier, part, project)** triples meeting all three conditions simultaneously.

We can store each triple directly in one table, or store three pairwise relations and **JOIN** them to produce valid triples. Are the two approaches always equivalent? **No.** They are equivalent only if a **business rule** confirms that every triple having all three pairwise relations is valid, and no separate constraint depends on all three factors together.

That is the intuition behind **join dependency (JD)**, the central concept when studying **Fifth Normal Form (5NF)**, also called **Project-Join Normal Form (PJNF)**.

In the **Data Normalization** chapter of the **DATABASE_FUNDAMENTALS** module, this lesson connects JD/5NF with relational design, keys, functional dependencies, integrity constraints, SQL, and schema choices for transactional systems. The goal is **knowing when decomposing a relation into multiple projections and rejoining is semantically accurate**, rather than mechanically applying "more tables is cleaner."

## 1. Background: relations, projection, and join

In the relational model, a **relation** is a set of tuples over specified attributes. For example, relation:

```text
Eligible(S, P, J)

S = Supplier
P = Part
J = Project
```

Each tuple `(S, P, J)` can be read as "supplier S is permitted to supply part P to project J," **if that is the business-agreed semantics**.

Two core operations:

- **Projection** `π_{S,P}(Eligible)`: takes `(S,P)` pairs occurring in the relation, removing duplicates under set semantics.
- **Natural join** `R1 ⋈ R2`: matches tuples with equal values on identically named attributes, forming tuples over the union of attributes.

Example:

```text
π_{S,P}(Eligible)   = (supplier, part) pairs
π_{S,J}(Eligible)   = (supplier, project) pairs
π_{P,J}(Eligible)   = (part, project) pairs
```

In SQL, projection under **set semantics** can be written with `SELECT DISTINCT`:

```sql
SELECT DISTINCT supplier_id, part_id
FROM eligible_assignments;
```

Here `eligible_assignments` is an assumed table or view name illustrated cleanly in later sections. Remember that **SQL by default can retain duplicate rows (bag/multiset)** when `SELECT` omits `DISTINCT`, whereas relational normalization reasoning relies on set semantics.

**Key distinction:** projection **discards information about the full combination across separated attributes**; join can restore information only if sufficiently strong constraints dictate which combinations are genuinely valid.

## 2. Definition of a join dependency

Given relational schema `R(U)` with attribute set `U`. Suppose attribute sets `R1, R2, ..., Rn` are subsets of `U` whose union equals `U`.

A relation satisfies the **join dependency** denoted:

```text
*{R1, R2, ..., Rn}
```

if for **every valid state** `r` of the relation, it always holds that:

```text
r = π_R1(r) ⋈ π_R2(r) ⋈ ... ⋈ π_Rn(r)
```

That is: **projecting the relation onto the specified attribute groups and taking the natural join recovers the exact original relation** — missing no valid tuples and generating no spurious tuples.

For the three-attribute example:

```text
JD: *{SP, SJ, PJ}

Eligible(S,P,J)
  = π_SP(Eligible)
    ⋈ π_SJ(Eligible)
    ⋈ π_PJ(Eligible)
```

### 2.1. Distinguish necessary vs. sufficient conditions

If a triple `(S,P,J)` is in `Eligible`, **certainly** all three pairs `(S,P)`, `(S,J)`, and `(P,J)` appear in its three projections.

Yet the converse is **not automatically true**: three coexisting pairs can come from **three different triples**; when joined, they produce a triple not necessarily in the original relation.

JD `*{SP,SJ,PJ}` asserts the **converse also holds** per business rules:

> A triple is permitted if and only if all three corresponding pairs are permitted.

If any other reason exists to reject a specific triple even when all three pairs are valid, this JD **does not hold** for that relation.

### 2.2. Trivial and non-trivial join dependencies

A JD is **trivial** if one of its components already contains the **entire attribute set `U`** of the relation. Example:

```text
*{SPJ, SP}
```

Joining `Eligible(S,P,J)` with its own `SP` projection imposes no new business constraint.

JD `*{SP,SJ,PJ}` on schema `SPJ` is **non-trivial**: no component contains all three attributes. It can be a real constraint requiring proof from the business domain.

### 2.3. A JD is a rule across all valid states

A data snapshot that happens to satisfy the join formula **is not enough** to prove a join dependency always holds. Ask:

**"Can any valid state exist where all three pairs are permitted, yet the triple combination is not permitted?"**

If yes, JD `*{SP,SJ,PJ}` is refuted. This is the exact same way functional dependency assumptions are tested: consider **all business-permitted cases**, not only existing data.

## 3. Business scenario where a join dependency holds

Suppose the enterprise has **three independent pairwise facts**:

1. `SupplierPart(S,P)`: supplier `S` has the capability and approval to sell part `P`.
2. `SupplierProject(S,J)`: supplier `S` is approved to join project `J`.
3. `ProjectPart(P,J)`: project `J` uses and permits ordering part `P`.

**Explicitly confirmed business rule:**

> S is eligible to supply P to J **if and only if** `SupplierPart(S,P)`, `SupplierProject(S,J)`, and `ProjectPart(P,J)` all exist; there are no bans, quotas, contracts, or special rules specific to the triple (S,P,J).

Under this rule, the relation of **eligible triples** can be **derived** from the three pairwise relations. Each triple need not be stored redundantly as an independent fact.

**Semantic warning:** "eligible to supply" is completely different from "actually delivered." A supplier being permitted to sell a part and join a project **does not prove a delivery occurred**, how much was delivered, when, or at what price. An actual delivery needs a transaction entity with its own ID and historical attributes.

### 3.1. Table of valid triples

In a simple example, there are two suppliers `S1`, `S2`; two parts `P1`, `P2`; two projects `J1`, `J2`.

Relation `Eligible(S,P,J)` contains:

| S | P | J | Explanation |
| --- | --- | --- | --- |
| S1 | P1 | J1 | S1 is eligible to supply P1 to J1. |
| S1 | P1 | J2 | S1 is eligible to supply P1 to J2. |
| S1 | P2 | J1 | S1 is eligible to supply P2 to J1. |
| S2 | P1 | J1 | S2 is eligible to supply P1 to J1. |

**Tuple `(S1,P2,J2)` is absent** because `P2` is not yet accepted by project `J2`. Other combinations are absent for lacking one or more corresponding pairs.

### 3.2. Projecting into three pairwise relations

**`SupplierPart(S,P)`:**

| S | P |
| --- | --- |
| S1 | P1 |
| S1 | P2 |
| S2 | P1 |

**`SupplierProject(S,J)`:**

| S | J |
| --- | --- |
| S1 | J1 |
| S1 | J2 |
| S2 | J1 |

**`ProjectPart(P,J)`:**

| P | J |
| --- | --- |
| P1 | J1 |
| P1 | J2 |
| P2 | J1 |

These three tables capture the **three relation types truly present in the business**. Under the "all three pairs suffice" rule, they serve as simple, unambiguous sources of data.

## 4. Joining three projections: seeing the JD in action

First join `SupplierPart` with `SupplierProject` on `S`:

```text
SupplierPart(S,P) ⋈ SupplierProject(S,J)
```

Intermediate result:

| S | P | J | Finally valid? |
| --- | --- | --- | --- |
| S1 | P1 | J1 | Yes |
| S1 | P1 | J2 | Yes |
| S1 | P2 | J1 | Yes |
| S1 | **P2** | **J2** | **No**, missing pair (P2,J2). |
| S2 | P1 | J1 | Yes |

The first two tables **are not enough for exact recovery**: they produce the intermediate tuple `(S1,P2,J2)`. When joined further with `ProjectPart(P,J)`, that tuple is eliminated because `(P2,J2)` is missing from the third table.

Final result:

```text
SupplierPart(S,P)
   ⋈ SupplierProject(S,J)
   ⋈ ProjectPart(P,J)

= {
  (S1,P1,J1),
  (S1,P1,J2),
  (S1,P2,J1),
  (S2,P1,J1)
}
```

The output **matches exactly** the four tuples of `Eligible`.

```mermaid
flowchart TD
    A["SupplierPart(S,P): 3 pairs"] --> D["JOIN on S: 5 temp triples"]
    B["SupplierProject(S,J): 3 pairs"] --> D
    D --> E["JOIN on (P,J)"]
    C["ProjectPart(P,J): 3 pairs"] --> E
    E --> F["4 eligible triples"]
    E --> G["Drop (S1,P2,J2) as (P2,J2) is missing"]
```

In **this data state**, joining the three projections produces no spurious tuples. Under the **business rule in section 3**, that property holds across all valid states, so JD `*{SP,SJ,PJ}` holds.

### 4.1. Why can't we keep just two pairwise relations?

If we only kept `SupplierPart(S,P)` and `SupplierProject(S,J)`, we would lack `ProjectPart(P,J)` to filter out `(S1,P2,J2)`. A two-table join cannot express "that project actually accepts that part."

Similarly, joining only `SP` with `PJ` or `SJ` with `PJ` can generate triples lacking confirmation from the missing pair. A JD needs **all of its components**; you cannot arbitrarily drop a projection just to have fewer tables.

## 5. Counterexample: when joining produces spurious triples

Change the **business meaning**. Suppose this is not "permitted combinations," but **actual assignments individually approved per triple**. Data has only three rows:

| S | P | J |
| --- | --- | --- |
| S1 | P1 | J2 |
| S1 | P2 | J1 |
| S2 | P1 | J1 |

Specifically, `(S1,P1,J1)` is **not approved**, even though S1 can supply P1, S1 participates in J1, and J1 uses P1.

Projecting those three rows into pairs:

```text
SP = {(S1,P1), (S1,P2), (S2,P1)}
SJ = {(S1,J1), (S1,J2), (S2,J1)}
PJ = {(P1,J1), (P1,J2), (P2,J1)}
```

yields **the exact same three pair tables as in section 3**, because every pair of `(S1,P1,J1)` already appeared in one of the other triples.

Rejoining those three tables produces **four** rows, including:

```text
(S1, P1, J1) — unapproved tuple in the original data
```

That is a **spurious tuple** compared to the actual approved assignments. This three-row relation **does not satisfy** JD `*{SP,SJ,PJ}`.

### 5.1. Significance of the counterexample

Two different triple sets — the four-row set in section 3 and the three-row set in section 5 — have **identical two-attribute projections**. Therefore, if the business allows both states, **original triples cannot be uniquely recovered from three pairwise relations alone**.

We must know whether **the presence or absence of the triple itself** is an independent business fact. If yes, storing the ternary relation is appropriate, and decomposing into three pairwise tables loses information.

### 5.2. The "three pairs suffice" rule must be verified

Questions used to refute a JD:

- Can S be allowed to sell P, S be allowed in J, and J need P, **yet S is banned from selling P to J** due to contract clauses?
- Can a **specific triple assignment** be approved or revoked while keeping all three pairs intact?
- Can the same S–P–J have multiple deliveries, each with different dates and quantities?
- Are there quotas, prices, effective dates, or approval rules depending on **all three factors simultaneously**?

If the answer is **yes** to scenarios introducing an independent triple-level constraint, you must not assert the ternary relation satisfies `*{SP,SJ,PJ}`.

**Intermediate conclusion:** **Sample data only illustrates or supplies counterexamples; business rules determine JDs.**

## 6. How do functional, multivalued, and join dependencies differ?

### 6.1. Functional dependency (FD)

```text
X → Y
```

Means two rows with the same X must have the same Y. For example, in a current product catalog table:

```text
product_id → product_name
```

FDs describe **uniquely determined values**, not directly whether a relation can be split into multiple tables and rejoined.

### 6.2. Multivalued dependency (MVD)

```text
X ↠ Y
```

Intuition: for a fixed X, the set of Y values is **independent** of the relation's remaining attributes. On schema `R(X,Y,Z)`, a matching MVD enables:

```text
R(X,Y,Z) = π_XY(R) ⋈ π_XZ(R)
```

For example, an employee has multiple skills and multiple languages, **every skill combining independently with every language**:

| employee | skill | language |
| --- | --- | --- |
| E1 | SQL | vi |
| E1 | SQL | en |
| E1 | Python | vi |
| E1 | Python | en |

If there is no special constraint linking specific skills to languages, `EmployeeSkill(employee,skill)` and `EmployeeLanguage(employee,language)` can be stored and joined back. This is the classic problem addressed by **4NF**.

**Caution:** if an employee applies **only certain** skills in certain languages, the three-attribute table holds meaningful specific combinations; never assume every combination is valid.

### 6.3. Join dependency (JD)

JD generalizes lossless decomposition into **two or more projections**. An MVD across three attribute groups can be expressed as a **two-component** JD; JD `*{SP,SJ,PJ}` requires **three** pairwise projections.

| Constraint type | Example | Key point to remember |
| --- | --- | --- |
| FD | `product_id → product_name` | One X has at most one valid Y. |
| MVD | `employee ↠ skill` | Set Y is independent of other attributes per business rules; relates to 4NF. |
| JD | `*{SP,SJ,PJ}` | Entire relation is reconstructed from JOIN of projections; relates to 5NF. |

### 6.4. Why is S–P–J in the spirit of 5NF?

Across the four tuples in section 3:

- `S1` has both `P1` and `P2`, and both `J1` and `J2`, **yet lacks** `(S1,P2,J2)`. So P and J cannot be considered **completely independent given fixed S**.
- `P1` has both `S1` and `S2`, and both `J1` and `J2`, **yet lacks** `(S2,P1,J2)`. So S and J are not independent given fixed P.
- `J1` has both `S1` and `S2`, and both `P1` and `P2`, **yet lacks** `(S2,P2,J1)`. So S and P are not independent given fixed J.

Hence ordinary **two-part decompositions** cannot accurately represent the relation, whereas **the three projections `SP`, `SJ`, `PJ` can** under the JD. This is the subtle join dependency that analysis relying solely on FDs and MVDs misses.

## 7. How is Fifth Normal Form (5NF) defined?

A relational schema is in **5NF / PJNF** when **every non-trivial join dependency holding on the schema is implied by the candidate keys** of that schema.

Practical phrasing:

> There remains no non-trivial join dependency rule, independent of key definitions, forcing us to decompose the relation further to avoid redundancy from storing derivable combinations repeatedly.

This definition **does not say every three-column table must split into three tables**, nor **does it say simply having a primary key achieves 5NF**.

### 7.1. Candidate key of the S–P–J relation

In `Eligible(S,P,J)` from section 3, assuming **no non-trivial functional dependencies** among attributes:

- `S` does not determine `P` or `J`.
- `P` does not determine `S` or `J`.
- `J` does not determine `S` or `P`.
- `(S,P)` does not determine `J` because `(S1,P1)` appears with both J1 and J2.
- `(S,J)` does not determine `P` because `(S1,J1)` appears with both P1 and P2.
- `(P,J)` does not determine `S` because `(P1,J1)` appears with both S1 and S2.

Thus, **the full triple `(S,P,J)`** is the candidate key of the three-attribute table under these assumptions.

If we declare:

```sql
PRIMARY KEY (supplier_id, part_id, project_id)
```

the DBMS prevents storing **duplicate identical triples**, yet still permits the three-row state in section 5. In other words, **the triple key does not imply JD `*{SP,SJ,PJ}`**; the JD is an additional business rule.

### 7.2. Why might a triple table not be in 5NF?

If the business confirms JD `*{SP,SJ,PJ}` across **all valid states**, while that JD **is not implied by candidate key `SPJ` alone**, then the triple table carries a **non-trivial join dependency unexplained by keys**. By definition, that schema **is not in 5NF**.

We can decompose into:

```text
SupplierPart(S,P)
SupplierProject(S,J)
ProjectPart(P,J)
```

The three two-attribute tables record the three underlying business facts; eligible triples are **computed via JOIN**. In this example, those three simple tables no longer carry the three-way join dependency of the original table.

### 7.3. Why isn't sample data enough to conclude "5NF"?

To confirm a schema is in 5NF, you must evaluate **the JDs holding under business rules**, not just check data at one instant. A table can appear free of duplicate data, free of non-key FDs, and in 4NF, yet still harbor a three-component JD from business rules.

Conversely, a triple table **can perfectly well be in 5NF** if the ternary relation is an independent fact with no non-trivial JDs beyond key implications. **5NF does not force splitting business facts that genuinely need triple-level storage.**

## 8. Lossless join and dependency preservation

When decomposing a relation, two criteria matter:

### 8.1. Lossless-join decomposition

Given `R` and projected relations `R1, R2, ...`, the decomposition is **lossless** if joining them returns **exact** rows of `R` in **every valid state**:

```text
R = R1 ⋈ R2 ⋈ ... ⋈ Rn
```

This is literally the content of the corresponding JD. If JOIN generates extra tuples absent from the original data, the decomposition is **lossy** — counterintuitively, "loss" here manifests by **adding spurious tuples**, because we lost the information that a combination is **not permitted**.

### 8.2. Dependency preservation

A decomposition **preserves dependencies** when required constraints can be derived/checked from constraints on the decomposed tables without reconstructing the full original table each time.

In the example, three binary facts are stored in three tables, each with a composite key protecting unique value pairs. The rule "a triple is eligible **if and only if** all three pairs exist" is expressed by **the definition of the JOIN view**, rather than maintaining redundant stored triple records.

However, **a lossless decomposition does not automatically make all other business constraints easy to check**. If complex three-way rules remain, supplemental constraint solutions or keeping the triple model may be needed.

### 8.3. Do not equate SQL JOIN with a mathematical proof

In relational theory, projections and joins operate on sets. In practical SQL:

- `SELECT` can retain duplicate rows, so use `DISTINCT` to simulate set projection.
- `NULL` gives join comparisons three-valued logic; JD proofs are normally framed on models with definite values. For key and FK IDs, prefer `NOT NULL` when relationships are mandatory.
- DBMSs may apply different collations, data types, and join conditions; use **exact composite keys**.
- A matching JOIN output on sample data **does not prove** a JD constraint holds for all valid data.

## 9. Implementing the decomposed model in SQL

Suppose the business rule **all three pairs suffice for eligibility** has been confirmed. We can design three catalog tables and three pairwise relation tables. The SQL example below illustrates common syntax close to PostgreSQL.

### 9.1. Catalog tables

```sql
CREATE TABLE suppliers (
    supplier_id VARCHAR(10) PRIMARY KEY,
    supplier_name VARCHAR(100) NOT NULL
);

CREATE TABLE parts (
    part_id VARCHAR(10) PRIMARY KEY,
    part_name VARCHAR(100) NOT NULL
);

CREATE TABLE projects (
    project_id VARCHAR(10) PRIMARY KEY,
    project_name VARCHAR(100) NOT NULL
);
```

### 9.2. Three tables expressing three pairwise relations

```sql
CREATE TABLE supplier_parts (
    supplier_id VARCHAR(10) NOT NULL,
    part_id VARCHAR(10) NOT NULL,
    PRIMARY KEY (supplier_id, part_id),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
    FOREIGN KEY (part_id) REFERENCES parts(part_id)
);

CREATE TABLE supplier_projects (
    supplier_id VARCHAR(10) NOT NULL,
    project_id VARCHAR(10) NOT NULL,
    PRIMARY KEY (supplier_id, project_id),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);

CREATE TABLE project_parts (
    project_id VARCHAR(10) NOT NULL,
    part_id VARCHAR(10) NOT NULL,
    PRIMARY KEY (project_id, part_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id),
    FOREIGN KEY (part_id) REFERENCES parts(part_id)
);
```

Each composite `PRIMARY KEY` ensures no two rows duplicate **the same pair**. Each `FOREIGN KEY` ensures referenced elements exist in catalog tables. **No table persistently stores `(supplier_id, part_id, project_id)` triples**.

### 9.3. Loading matching sample data

```sql
INSERT INTO suppliers (supplier_id, supplier_name)
VALUES ('S1', 'Supplier 1'), ('S2', 'Supplier 2');

INSERT INTO parts (part_id, part_name)
VALUES ('P1', 'Part 1'), ('P2', 'Part 2');

INSERT INTO projects (project_id, project_name)
VALUES ('J1', 'Project 1'), ('J2', 'Project 2');

INSERT INTO supplier_parts (supplier_id, part_id)
VALUES ('S1', 'P1'), ('S1', 'P2'), ('S2', 'P1');

INSERT INTO supplier_projects (supplier_id, project_id)
VALUES ('S1', 'J1'), ('S1', 'J2'), ('S2', 'J1');

INSERT INTO project_parts (project_id, part_id)
VALUES ('J1', 'P1'), ('J2', 'P1'), ('J1', 'P2');
```

### 9.4. Building a view of eligible triples

```sql
CREATE VIEW eligible_assignments AS
SELECT
    sp.supplier_id,
    sp.part_id,
    sj.project_id
FROM supplier_parts AS sp
JOIN supplier_projects AS sj
    ON sj.supplier_id = sp.supplier_id
JOIN project_parts AS pj
    ON pj.part_id = sp.part_id
   AND pj.project_id = sj.project_id;
```

Query:

```sql
SELECT supplier_id, part_id, project_id
FROM eligible_assignments
ORDER BY supplier_id, part_id, project_id;
```

Output:

| supplier_id | part_id | project_id |
| --- | --- | --- |
| S1 | P1 | J1 |
| S1 | P1 | J2 |
| S1 | P2 | J1 |
| S2 | P1 | J1 |

**Tuple `(S1,P2,J2)` does not appear** because `(J2,P2)` is missing from `project_parts`. Composite keys allow each pair at most once, so the view in this example produces no duplicate copies of the same triple from duplicate pair records.

### 9.5. Adding one pair alters the derived output

If project J2 begins accepting part P2:

```sql
INSERT INTO project_parts (project_id, part_id)
VALUES ('J2', 'P2');
```

the view automatically surfaces the new tuple:

```text
(S1, P2, J2)
```

That is **correct** if business rules established that three matching pairs suffice for eligibility. If this automatic appearance is **wrong per business rules**, that signals we **must not** represent all supply permissions solely via the three pair tables.

## 10. When must the triple table be kept?

Not every three-attribute relation can or should be split into three pairwise tables.

### 10.1. An assignment or transaction is a three-way fact

For example, the system records **specifically approved assignments**, not all eligible combinations:

```sql
CREATE TABLE approved_assignments (
    supplier_id VARCHAR(10) NOT NULL,
    part_id VARCHAR(10) NOT NULL,
    project_id VARCHAR(10) NOT NULL,
    approved_at TIMESTAMP NOT NULL,
    PRIMARY KEY (supplier_id, part_id, project_id),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
    FOREIGN KEY (part_id) REFERENCES parts(part_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);
```

A triple can be eligible from the pairs yet **not approved yet**. Then `approved_assignments` stores approval events or status at the triple level, independent of the three pair tables.

If each triple can be approved multiple times in history, a triple primary key is insufficient to identify **approval occurrences**; add `approval_id`, versions, or timestamps/history structure accordingly.

### 10.2. Actual deliveries need event IDs

```sql
CREATE TABLE deliveries (
    delivery_id BIGINT PRIMARY KEY,
    supplier_id VARCHAR(10) NOT NULL,
    part_id VARCHAR(10) NOT NULL,
    project_id VARCHAR(10) NOT NULL,
    delivered_at TIMESTAMP NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
    FOREIGN KEY (part_id) REFERENCES parts(part_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);
```

A supplier can deliver the same part to the same project **multiple times**. `delivery_id` identifies each delivery; `quantity` and `delivered_at` belong to the delivery event. These events cannot be derived solely from the three eligibility relations.

The foreign keys above verify component IDs exist, yet **do not automatically check** whether the triple is eligible in `eligible_assignments`. If business rules require all three pairs before delivery, the application or an appropriate DBMS mechanism must enforce this condition **consistently under concurrency**.

### 10.3. Three-way exceptions

There may be a rule "S1 supplies P1, S1 participates in J1, J1 uses P1, yet **S1 is barred from delivering P1 to J1** due to a contract conflict." This is a constraint **specifically at the triple level**. It cannot be expressed by deleting a pair if that pair remains valid in other contexts.

Then you may need a **triple ban-exception** table, an explicit approval table, or a ternary relation storing actual permissions. If combining pair rules with a ban list, define how both datasets compose; that already differs from a pure JD `*{SP,SJ,PJ}`.

## 11. How to evaluate whether 5NF normalization is needed

Here is a suggested workflow for data designers:

1. **Identify what fact the relation holds:** supply capability, participation eligibility, approved assignment, or occurred transaction? These concepts are not synonymous.
2. **Write attributes and candidate keys:** e.g., `R(S,P,J)` with triple key under current rules.
3. **Identify functional dependencies (FDs):** does one ID determine other attributes; are there composite keys or tenant/time scopes?
4. **Check multivalued dependencies (MVDs) and 4NF issues:** is any multi-valued set independent of another set given a shared attribute?
5. **Find business-meaningful projections:** are `SP`, `SJ`, `PJ` three independent relations with separate lifecycles?
6. **Propose a JD:** ask whether every triple having all corresponding pairs must exist.
7. **Look for counterexamples:** can a specific triple be approved/revoked without changing the pairs? Is the three-row case in section 5 valid?
8. **If the JD holds, check whether it is implied by keys:** does a non-trivial join dependency add information beyond the keys? If so, consider decomposition.
9. **Check lossless join and post-split constraints:** how are orphan records prevented; which JOINs recover the exact relation?
10. **Consider operational costs:** frequency of combination queries, data volume, indexes, transactions, concurrency levels, and reporting/analytics patterns.

For problems with three or more roles, **evaluating semantics before writing DDL** matters far more than forcing a normal form by counting columns.

### 11.1. Decision flowchart

```mermaid
flowchart TD
    A["Relation R(S,P,J)"] --> B{"Are triples distinct facts?"}
    B -->|Yes| C["Keep triple model; define keys and history"]
    B -->|No| D{"Is each triple valid iff all 3 pairs exist?"}
    D -->|No| C
    D -->|Yes| E["JD *{SP,SJ,PJ} confirmed by business"]
    E --> F{"Non-trivial JD not implied by keys?"}
    F -->|Yes| G["Consider splitting into SP, SJ, PJ"]
    F -->|No| H["No need to split for this JD alone"]
    G --> I["Check lossless join, constraints, and JOIN cost"]
    C --> I
```

This diagram is an **analysis tool**, not an automated algorithm proving all JDs. For larger relations, identifying every join dependency can be hard and demands deep domain knowledge.

## 12. Integrity, concurrent access, and performance

### 12.1. Three pair tables change independently

In the decomposed model, each table has its own lifecycle:

- Supplier adds capability P2: insert into `supplier_parts`.
- Supplier is allowed into J2: insert into `supplier_projects`.
- Project J2 accepts P2: insert into `project_parts`.

Each change can cause **multiple** triples to become or cease being eligible in the view. This is not a join bug: it is the consequence of the **business rule combining three pairwise conditions**.

If multiple relations must be updated together to publish a consistent approval batch, consider **transactions** and proper isolation levels. Standard SQL views evaluate results from the data state visible to the query under the DBMS's consistency guarantees.

### 12.2. Foreign keys and indexes

The three pair tables use composite `PRIMARY KEY`s, yet index column ordering may not be optimal for all query directions. For instance:

```sql
SELECT project_id
FROM supplier_projects
WHERE supplier_id = 'S1'
ORDER BY project_id;
```

can benefit from a key/index starting with `supplier_id`, depending on the optimizer. Conversely, "list all suppliers approved for J1" may require evaluating an index leading with `project_id`.

**Do not blindly create indexes for every column permutation.** Balance table size, selectivity, query patterns, write overhead, execution plans, and DBMS characteristics.

### 12.3. Cost of three-way joins

A 5NF design can require extra joins in some reports. For frequently queried combinations, the system can consider:

- Tuning queries and indexes.
- Using **views** to centralize JOIN expressions.
- Using **materialized views** or derived summary tables for speedup if the DBMS/architecture supports them with a reliable refresh mechanism.
- Building a read model layer in an appropriate architecture, while keeping source constraints and sync rules clear.

**Materialized views/derived tables do not alter underlying business truth.** They are optimization copies, not reasons to skip JD rules or leave inconsistent data versions.

### 12.4. 5NF and analytical systems

Transactional systems prioritize enforcing accurate data and clear sources of truth. Analytical systems may intentionally use wide tables or dimensional models to serve fast queries.

**Denormalizing** analytical data is not inherently wrong if pipelines guarantee record construction, source keys, refresh timing, and mutation handling; however, you must understand sync costs and the risk of miscounting when JOINing multi-valued relations.

## 13. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Whenever a key has three columns, split into three pair tables." | Split only when the corresponding JD **holds per business rules** and decomposition is justified. |
| "Recoverable from pairs in today's data means the JD always holds." | A JD is a constraint over **all valid states**, not coincidental observation. |
| "A triple primary key enforces the JD." | `PRIMARY KEY(S,P,J)` only blocks duplicate triples; it does not force a triple to appear when three pairs exist. |
| "Three valid pairs mean delivery already occurred." | Eligibility ≠ an occurred delivery event. |
| "Joining any two projections is always lossless." | Can create spurious tuples; e.g., `SP ⋈ SJ` produces `(S1,P2,J2)`. |
| "5NF is a type of FD constraint." | JDs generalize FD-only analysis; related yet not identical to FDs. |
| "Reaching 4NF guarantees 5NF." | Multi-component JDs not implied by keys can still exist. |
| "Whenever JOIN produces extra rows, SQL is wrong." | JOIN can be right under eligibility rules; wrong if you wanted an actual assignment/event list. |
| "Splitting as many tables as possible is best." | Semantically wrong splits lose info; excessive splits raise complexity and JOIN cost. |
| "Adding `DISTINCT` fixes a lossy decomposition." | `DISTINCT` only removes identical duplicates; it cannot remove **distinct-valued spurious tuples**. |
| "FKs guarantee every triple is eligible." | Basic FKs check referenced codes exist; three-pair eligibility is a separate business rule. |
| "5NF removes all data duplication and maintenance cost." | It resolves appropriate join dependencies; history, performance, auth, transactions, and other constraints remain. |

## 14. Practice exercises with solutions

### Exercise 1 — Stating a join dependency

Given `R(S,P,J)`. Business rules confirm "a triple is permitted if and only if `SP`, `SJ`, and `PJ` all exist." Write the JD.

**Answer:**

```text
*{SP, SJ, PJ}

R = π_SP(R) ⋈ π_SJ(R) ⋈ π_PJ(R)
```

This is a **non-trivial** JD because no component contains all of `S,P,J`.

### Exercise 2 — Is joining two tables enough?

With section 3's sample data, when joining `SP ⋈ SJ`, which tuple appears that is not in `Eligible`? Why?

**Answer:** `(S1,P2,J2)` appears because both `(S1,P2)` and `(S1,J2)` exist. However, `(P2,J2)` is absent from `PJ`, so this tuple is eliminated in the third join step.

### Exercise 3 — Counting tuples after three joins

How many eligible triples do the three pair tables in section 3 yield?

**Answer:** **Four tuples**: `(S1,P1,J1)`, `(S1,P1,J2)`, `(S1,P2,J1)`, `(S2,P1,J1)`.

### Exercise 4 — Two relations with identical projections

Relation A has the four tuples in section 3. Relation B has only three tuples `(S1,P1,J2)`, `(S1,P2,J1)`, `(S2,P1,J1)`. Do they share the exact same three projections `SP`, `SJ`, `PJ`?

**Answer:** **Yes**. Every pair of the omitted tuple `(S1,P1,J1)` already appears in one of the remaining tuples. Thus projections cannot distinguish A from B; if B is a valid state, JD `*{SP,SJ,PJ}` **cannot** be a mandatory rule.

### Exercise 5 — 4NF and 5NF

Why can a relation satisfy 4NF yet fail 5NF?

**Answer:** 4NF handles non-trivial multivalued dependencies whose left-hand side is not a superkey. 5NF further examines more general JDs, such as `*{SP,SJ,PJ}` requiring three projections to reconstruct the relation; such a JD can hold per business rules without having a suitable two-part MVD to decompose earlier.

### Exercise 6 — Primary key is insufficient

Table `Eligible(S,P,J)` has `PRIMARY KEY(S,P,J)`. Can we conclude the table satisfies JD `*{SP,SJ,PJ}`?

**Answer:** **No.** The key only forbids duplicate triples. Relation B in Exercise 4 still has distinct triples satisfying the primary key, yet projecting and rejoining produces `(S1,P1,J1)`.

### Exercise 7 — Distinguishing "eligible" from "executed"

Supplier S1 can sell P1; is approved for J1; J1 needs P1. Can we conclude S1 **delivered 10 units of P1** to J1?

**Answer:** No. The three pairs only prove the triple is **eligible** under assumptions. A delivery event requires separate data on the shipment, timestamp, quantity, and transaction identifier.

### Exercise 8 — Exceptions invalidating the JD

S1 is banned from selling P1 to J1 due to a specific clause, while pairs `(S1,P1)`, `(S1,J1)`, `(P1,J1)` remain valid in other contexts. Should we store only `SP`, `SJ`, `PJ`?

**Answer:** No, if the pair tables are meant to be **the complete** source of truth for triple permissions. JOIN would generate the banned combination. Exceptions/permissions must be stored at the triple level or via a supplemental rule model.

### Exercise 9 — Writing a query joining pairs

Suppose `supplier_parts(supplier_id,part_id)`, `supplier_projects(supplier_id,project_id)`, and `project_parts(project_id,part_id)` exist. Write SQL returning all eligible triples.

**Answer:**

```sql
SELECT sp.supplier_id, sp.part_id, sj.project_id
FROM supplier_parts AS sp
JOIN supplier_projects AS sj
    ON sj.supplier_id = sp.supplier_id
JOIN project_parts AS pj
    ON pj.part_id = sp.part_id
   AND pj.project_id = sj.project_id
ORDER BY sp.supplier_id, sp.part_id, sj.project_id;
```

Composite keys on the pairs curb duplicate data; also verify source data and key scope in real deployments.

### Exercise 10 — What happens when adding a pair?

With section 3's data, add `(J2,P2)` to `ProjectPart`. Which new triple appears via JOIN?

**Answer:** `(S1,P2,J2)`. Because S1 already has pairs with P2 and J2, the only missing piece was J2 accepting P2. The derived output changes automatically **if** the three pairwise conditions are sufficient.

### Exercise 11 — Repeated delivery entities

A supplier delivers the same part to the same project on two different dates. Should `PRIMARY KEY(S,P,J)` be used on the delivery history table?

**Answer:** No, if multiple deliveries for the same triple must be kept. Use `delivery_id` or an appropriate event identifier alongside timestamp, quantity, and FKs; never confuse a JD of an **eligible set** with a log of **occurred events**.

### Exercise 12 — Pair tables and NULL

Why do `supplier_parts`, `supplier_projects`, and `project_parts` in the example declare `NOT NULL` on key components?

**Answer:** A pairwise relationship is meaningful only when both entities are identified; `PRIMARY KEY` also requires key components to be non-`NULL` in standard relational DBMSs. Foreign keys ensure IDs are real; avoiding partial NULL pairs prevents ambiguous join interpretation.

### Exercise 13 — Spotting an overly strong claim

Someone says: "I JOINed the projections and today's output matched the original table, so I proved 5NF." What are at least two flaws?

**Answer:** (1) One current dataset does not prove a JD holds across all valid states; business confirmation and counterexample checks are needed. (2) Reaching 5NF requires checking **every non-trivial JD** on the schema and whether it follows from candidate keys; one matching JOIN does not establish the entire normal form.

### Exercise 14 — Choosing design by semantics

An event platform has `Speaker`, `Topic`, and `Session`. Rules: the speaker knows the topic, the speaker is registered for the session, and the session covers the topic; however, organizers **must individually approve each speaker–topic–session combination**.

Should the three pair tables serve as the entire source of truth for approved combinations?

**Suggested answer:** No. The three pair tables describe necessary but **insufficient** conditions: individual triple approval is an independent fact. Use `ApprovedPresentation(speaker_id,topic_id,session_id,...)` with appropriate keys/constraints; keep the pair tables if they carry independent meaning and check prerequisites before approval.

## Key notes

**Join dependency** `*{R1, R2, ..., Rn}` commits that a relation is recovered **exactly** by JOINing the corresponding projections in **all valid states**. For `Eligible(S,P,J)`, JD `*{SP,SJ,PJ}` holds only when the three pairwise relations are **necessary and sufficient conditions** to form a valid triple.

**5NF/PJNF** requires every non-trivial JD holding on the schema to be implied by its candidate keys. If a three-way JD adds constraints beyond the keys, decomposing into pairwise relations and computing triples via JOIN may be considered. However, if an assignment, approval, or event is an **independent triple-level fact**, splitting into three projections can **generate spurious tuples and lose data semantics**.

**Most important principle:** never normalize purely by table shape. Verify **business rules, join dependencies, lossless join capability, keys/constraints, and usage cost** before deciding to split or keep a relation.
