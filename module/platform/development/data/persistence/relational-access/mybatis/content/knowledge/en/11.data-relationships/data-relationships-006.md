# Preserving Parent Object Identity Across Multiple Rows

In MYBATIS, the application takes full control of writing SQL and declaring how results are mapped to Java. When a parent object has multiple child objects, a join query usually repeats parent data across multiple rows. The Java result must preserve the parent's identity: rows describing the same department must contribute to the same department object in the result graph, while two distinct departments must remain distinct even if their display names match.

This lesson belongs to the **Data Relationships** chapter and focuses on parent identity, grouping rows via `resultMap`, and the boundaries of the "same object" concept. The content connects to Mappers, `SqlSession`, collections, composite keys, result ordering, and testing, while helping avoid confusion with caching or Java equality rules.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish a SQL row from a parent object in Java results.
- Choose a stable and sufficiently unique set of attributes to identify a parent.
- Use `<id>` and `collection` to group multiple rows into a single parent.
- Keep two different parents separate when they share identical descriptive data.
- Recognize keys that are too narrow, keys that vary by row, and missing identity columns.
- Distinguish identity within a result graph from Java reference identity and session caching.

## 2. The Problem Arising from One-to-Many Relationships

Suppose one department has two employees:

```text
Department 10
    Employee 101
    Employee 102
```

A SQL join may return:

```text
department_id    department_name    employee_id
10               Engineering        101
10               Engineering        102
```

If you create a new `DepartmentView` for every row, the result becomes:

```text
Department 10 → [Employee 101]
Department 10 → [Employee 102]
```

Whereas the desired read contract is:

```text
Department 10 → [Employee 101, Employee 102]
```

The two rows do not represent two departments. They are two occurrences of the same department identity within a join result.

You must also handle the reverse case: two departments with the same name are not the same department. You must not merge them by name just because the data looks similar.

## 3. Identity vs. Descriptive Data

An object typically has:

| Attribute group | Example | Role |
| --- | --- | --- |
| Identity | `departmentId` | Distinguishes this department from another |
| Descriptive | `name`, `code` per specific model | Provides information about the department |
| Relationship | `employees` | Holds related objects |

A descriptive attribute may have a unique constraint in the schema and be chosen as an identifier in an appropriate design. However, do not infer identity merely because a field happens not to collide in a test dataset.

For tables with stable numeric primary keys, the primary key column is usually the clearest choice for identifying read objects.

In `resultMap`:

```xml
<id property="id" column="department_id" />
```

both assigns the value to the property and declares the object-identifying component for nested result processing.

Descriptive fields use `<result>`:

```xml
<result property="code" column="department_code" />
<result property="name" column="department_name" />
```

## 4. Schema and Illustrative Dataset

```sql
CREATE TABLE department (
    id BIGINT PRIMARY KEY,
    department_code VARCHAR(40) NOT NULL UNIQUE,
    department_name VARCHAR(120) NOT NULL
);

CREATE TABLE employee (
    id BIGINT PRIMARY KEY,
    department_id BIGINT NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    job_title VARCHAR(80) NOT NULL,
    FOREIGN KEY (department_id) REFERENCES department(id)
);
```

Data:

```sql
INSERT INTO department (id, department_code, department_name)
VALUES (10, 'DEV', 'Engineering');

INSERT INTO department (id, department_code, department_name)
VALUES (20, 'QA', 'Engineering');

INSERT INTO department (id, department_code, department_name)
VALUES (30, 'RND', 'Research');

INSERT INTO employee (id, department_id, full_name, job_title)
VALUES (101, 10, 'Nguyễn An', 'Engineer');

INSERT INTO employee (id, department_id, full_name, job_title)
VALUES (102, 10, 'Nguyễn An', 'Tech Lead');

INSERT INTO employee (id, department_id, full_name, job_title)
VALUES (201, 20, 'Trần Bình', 'Tester');
```

This dataset has three important characteristics:

1. Two departments with different IDs but the same name.
2. Two employees with different IDs but the same name inside one department.
3. One department with no employees.

These scenarios expose wrong assumptions that a "one child per parent, all names distinct" dataset fails to catch.

## 5. Java Model for a Department Graph

### 5.1. Employee

```java
package com.example.department;

public class EmployeeView {
    private Long id;
    private String fullName;
    private String jobTitle;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getJobTitle() {
        return jobTitle;
    }

    public void setJobTitle(String jobTitle) {
        this.jobTitle = jobTitle;
    }
}
```

### 5.2. Department

```java
package com.example.department;

import java.util.ArrayList;
import java.util.List;

public class DepartmentView {
    private Long id;
    private String code;
    private String name;
    private List<EmployeeView> employees = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public List<EmployeeView> getEmployees() {
        return employees;
    }

    public void setEmployees(List<EmployeeView> employees) {
        this.employees = employees;
    }
}
```

An empty collection represents a department that exists but has no employees in the result. This differs from the department not being found.

## 6. Mapper Preserving One Parent Object per Identifier

### 6.1. Interface

```java
package com.example.department;

import java.util.List;

public interface DepartmentMapper {
    List<DepartmentView> findAllWithEmployees();
}
```

### 6.2. Complete XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.department.DepartmentMapper">

    <resultMap id="departmentWithEmployeesMap"
               type="com.example.department.DepartmentView"
               autoMapping="false">
        <id property="id" column="department_id" />
        <result property="code" column="department_code" />
        <result property="name" column="department_name" />

        <collection property="employees"
                    ofType="com.example.department.EmployeeView"
                    notNullColumn="employee_id">
            <id property="id" column="employee_id" />
            <result property="fullName" column="employee_full_name" />
            <result property="jobTitle" column="employee_job_title" />
        </collection>
    </resultMap>

    <select id="findAllWithEmployees"
            resultMap="departmentWithEmployeesMap">
        SELECT
            d.id AS department_id,
            d.department_code AS department_code,
            d.department_name AS department_name,
            e.id AS employee_id,
            e.full_name AS employee_full_name,
            e.job_title AS employee_job_title
        FROM department d
        LEFT JOIN employee e
            ON e.department_id = d.id
        ORDER BY
            d.id,
            e.id
    </select>

</mapper>
```

### 6.3. Tracing Row by Row

SQL returns:

```text
department_id  employee_id
10             101
10             102
20             201
30             NULL
```

Conceptual grouping process:

| Row | Parent | Expected handling |
| --- | --- | --- |
| 1 | 10 | Create department 10, add employee 101 |
| 2 | 10 | Recognize department 10 again, add employee 102 to its collection |
| 3 | 20 | Create department 20 despite having the same name as department 10 |
| 4 | 30 | Create department 30, do not add a phantom employee from NULL columns |

The result has three parents, not four parents matching the SQL row count and not two parents matching the distinct name count.

`notNullColumn="employee_id"` declares the child element's presence condition. `<id>` inside the collection identifies employees independently from the department identifier.

## 7. What Must Stay Stable Across Rows of the Same Parent

### 7.1. The Identifying Value Set Must Not Change

Both rows of department `10` must carry the same parent-identifying key. Do not use a row number, employee ID, or an expression that varies per employee as part of the department identifier.

If a value that varies by child row is placed in the parent key, a single department can be split into multiple objects.

### 7.2. Single-Valued Parent Data Must Be Consistent

Rows with the same `department_id` must agree on `department_code` and `department_name` under this read model.

If a column mapped to a scalar parent property varies per employee, the contract does not define which value the parent should hold. Do not rely on whichever row happens to be processed first or last to make business decisions.

Place per-employee data in `EmployeeView`, or compute a meaningful aggregate value for the entire department.

### 7.3. The Identifying Column Must Be Returned

An `<id column="department_id">` in XML does not automatically add `department_id` to the `SELECT` clause. If the column is omitted or its alias is renamed without updating the mapping, parent grouping will no longer match the contract.

Verify SQL, result labels, and `resultMap` simultaneously. Seeing an `<id>` tag alone is not enough to conclude identity is preserved.

## 8. Keys That Are Too Narrow vs. Keys That Are Too Wide

### 8.1. Too Narrow: Using Department Name

If parents are identified only by `department_name`, departments `10` and `20` with the same name can be wrongly merged during nested mapping.

A test with only distinct names will never catch this bug.

### 8.2. Too Narrow: Missing Tenant

If the system uses identifier `(tenant_id, department_id)`, `department_id` alone is insufficient when multiple tenants can share the same value.

The declaration must express all components:

```xml
<resultMap id="tenantDepartmentMap"
           type="com.example.department.TenantDepartmentView"
           autoMapping="false">
    <id property="tenantId" column="tenant_id" />
    <id property="id" column="department_id" />
    <result property="name" column="department_name" />
</resultMap>
```

This extended example assumes the Java class and SQL contain the corresponding components. The test dataset should include two tenants using the same `department_id`.

### 8.3. Too Wide: Adding Child Information to Parent Identity

A department has two employees. If the parent identifier also depends on `employee_id`, two rows of the same department will have two different keys and will no longer be recognized as the same parent under the declared contract.

Choose a value set sufficient to distinguish departments, not one that distinguishes every SQL row.

### 8.4. Marking Every Property as an id

This does not automatically add extra safety. It can tie identity to unnecessary descriptive fields or expressions that vary per row.

For this lesson's model, `department_id` is sufficient. `code` and `name` continue to be mapped as descriptive data.

## 9. When Children Also Repeat Due to Other Joins

Suppose the query also joins employee skills:

```text
department_id  employee_id  skill_id
10             101          7
10             101          8
10             102          9
```

Both department and employee data can repeat. If the graph only needs an employee collection, `<id column="employee_id">` helps recognize that the first two rows both describe employee `101` in department `10`.

If skills are also needed, design an additional collection at the right level with identifiers for each skill. Do not use `skill_id` as the employee key, because that turns one employee with two skills into two employee elements.

Nested results have multiple identification scopes:

```text
Department
    → Employee within department context
        → Skill within employee context
```

A right parent key does not substitute for a right child key. Conversely, a right child identifier cannot fix two departments being merged into one parent.

## 10. Row Ordering and resultOrdered

An `ORDER BY d.id, e.id` keeps rows of the same parent contiguous and makes collection order predictable.

MyBatis can handle nested results through its identification mechanism, but if `resultOrdered="true"` is enabled, the author makes an extra promise: once moving to a new parent, no rows belonging to an earlier parent will appear later.

The following data violates that promise:

```text
department_id  employee_id
10             101
20             201
10             102
```

Do not enable `resultOrdered` hoping MyBatis will sort rows on its own. This attribute does not add `ORDER BY`, does not fix wrong keys, and does not enforce ordering in the database.

If the parent identifier has multiple components, ordering must group by the entire key. When page sizes or query sources change, safeguard this promise in SQL and corresponding tests.

## 11. Distinguishing Result Identity, Java Reference, and Cache

Three concepts are easily conflated:

| Concept | Question |
| --- | --- |
| Data identity | Is this the same department according to business/schema keys? |
| Java reference | Do two variables point to the same instance? |
| Cached result | Does a call reuse an existing result via session/cache mechanisms? |

Nested `resultMap` uses identification to build the right graph while processing results. That does not promise that every query across the entire application returns the exact same Java instance for the same `department_id`.

Two different methods may return two different DTO instances for the same department. Two different `SqlSession`s also do not share a global identity map merely because `<id>` is declared.

Session-level caching may cause certain calls to reuse results under the right conditions, but you should not rely on that to explain how join rows are grouped. ResultMap identity contracts and query cache keys solve different problems.

### 11.1. equals and hashCode Still Belong to the Java Model

A JavaBean does not automatically get ID-based `equals`/`hashCode` just because XML declares `<id>`. Changing the result collection to a `Set` also does not apply MyBatis's identification rules to a Java `Set`.

If the application needs to compare two objects by identity, implement appropriate comparison logic. If only verifying returned data, asserting IDs and relevant properties is usually clearer than requiring separate queries to always return the same object reference.

## 12. When Choosing Manual Assembly in the Java Layer

Another design returns flat DTOs and builds the graph manually. In that case, the assembly layer needs a structure to look up parents by a stable key rather than creating a new parent on every row.

The illustrative snippet below assumes `DepartmentEmployeeRow` is an already-mapped flat DTO with corresponding getters:

```java
java.util.Map<Long, DepartmentView> parents =
    new java.util.LinkedHashMap<>();

java.util.Map<Long, java.util.Set<Long>> employeeIdsByDepartment =
    new java.util.HashMap<>();

for (DepartmentEmployeeRow row : rows) {
    DepartmentView department = parents.computeIfAbsent(
        row.getDepartmentId(),
        id -> {
            DepartmentView value = new DepartmentView();
            value.setId(id);
            value.setCode(row.getDepartmentCode());
            value.setName(row.getDepartmentName());
            return value;
        }
    );

    if (row.getEmployeeId() != null) {
        java.util.Set<Long> seen = employeeIdsByDepartment.computeIfAbsent(
            department.getId(),
            id -> new java.util.HashSet<>()
        );

        if (seen.add(row.getEmployeeId())) {
            EmployeeView employee = new EmployeeView();
            employee.setId(row.getEmployeeId());
            employee.setFullName(row.getEmployeeFullName());
            employee.setJobTitle(row.getEmployeeJobTitle());
            department.getEmployees().add(employee);
        }
    }
}

java.util.List<DepartmentView> result =
    new java.util.ArrayList<>(parents.values());
```

This is an alternative architectural approach, not an extra step you must run after `resultMap` has already built the complete graph.

The responsibilities match those of nested results:

- Parent key is sufficiently unique and stable.
- Child elements are not added multiple times across rows.
- Child `NULL`s do not create phantom objects.
- Descriptive data for the same parent is consistent.

If using composite keys, have a stable key type representing all components. Avoid using an entire DTO with mutable fields as a Map key.

Do not group once via `resultMap` and then regroup again by name in the service layer. Doing so can break the identity boundaries properly established by the mapping layer.

## 13. Right Identity Does Not Recover Data Dropped by SQL

### 13.1. Paginating Joined Rows

Limiting to two SQL rows may fetch only two employees of department `10`, failing to form a page of two departments. A parent at a boundary can also end up missing child elements.

If the goal is paginating departments, select the page's parent set at the right level and then fetch full child data for those parents. Identifying keys cannot fetch back rows that SQL already cut off.

### 13.2. Filtering Employees While Expecting All Employees

If a `WHERE` condition on employees keeps only `job_title = 'Engineer'`, the resulting collection only contains matching individuals. The department is still identified accurately, but the child set has been filtered by SQL.

Distinguish between:

```text
Select departments having an Engineer, fetch all their employees
Select departments and return only their Engineer employees
```

The first contract may require separating the parent-selection condition, such as via `EXISTS`, from the branch fetching all children.

### 13.3. Join Cost Still Exists

Even when the final result has only one parent per ID, the database still has to process the joined rows. When multiple collections cause row counts to grow large, evaluate the query strategy rather than looking only at the final Java object count.

## 14. Verifying Parent Identity with Distinguishable Data

The snippets below serve as practical guidance, assuming data and test framework are prepared. The SQL is ordered by ID.

```java
List<DepartmentView> departments = mapper.findAllWithEmployees();

assertEquals(3, departments.size());

DepartmentView development = departments.get(0);
assertEquals(Long.valueOf(10L), development.getId());
assertEquals("DEV", development.getCode());
assertEquals("Engineering", development.getName());
assertEquals(2, development.getEmployees().size());
assertEquals(Long.valueOf(101L), development.getEmployees().get(0).getId());
assertEquals(Long.valueOf(102L), development.getEmployees().get(1).getId());
assertEquals("Engineer", development.getEmployees().get(0).getJobTitle());
assertEquals("Tech Lead", development.getEmployees().get(1).getJobTitle());

DepartmentView quality = departments.get(1);
assertEquals(Long.valueOf(20L), quality.getId());
assertEquals("QA", quality.getCode());
assertEquals("Engineering", quality.getName());
assertEquals(1, quality.getEmployees().size());
assertEquals(Long.valueOf(201L), quality.getEmployees().get(0).getId());

DepartmentView research = departments.get(2);
assertEquals(Long.valueOf(30L), research.getId());
assertNotNull(research.getEmployees());
assertTrue(research.getEmployees().isEmpty());
```

Checking parent uniqueness can be supplemented with an ID set:

```java
java.util.Set<Long> ids = departments.stream()
    .map(DepartmentView::getId)
    .collect(java.util.stream.Collectors.toSet());

assertEquals(java.util.Set.of(10L, 20L, 30L), ids);
assertEquals(ids.size(), departments.size());
```

These last two checks have distinct purposes: the ID set verifies exact identities, while comparing list size against set size catches the same ID being returned as multiple parent elements.

Do not simply convert the result to a `Set` and assert the `Set` has three elements; that can mask a duplicated parent list if Java equality rules already deduplicated them.

## 15. Diagnostic Workflow When Parents Are Split or Merged

1. Inspect what rows SQL actually returns before drawing conclusions from the final DTO.
2. Check whether identity labels are distinct between parent and child.
3. Write down the parent `<id>` value tuple for each row.
4. Look for the same parent whose key changes, or different parents whose keys match.
5. Compare parent scalar properties across rows sharing the same key.
6. Check child identity, `NULL` handling, and `notNullColumn`.
7. If using `resultOrdered`, verify rows are truly grouped contiguously.
8. Check whether filtering and pagination are dropping rows.

This checklist helps pinpoint the exact layer to fix. Do not reach for `DISTINCT`, switching to a `Set`, or turning on caching as a knee-jerk reaction before knowing whether the bug comes from SQL or object identification.

## 16. Practice Exercises

### Exercise 1: Tracing Identity Across SQL Rows

Sketch the graph after each row of the lesson's dataset. Identify which step creates a new parent and which step only adds a child to an existing parent.

### Exercise 2: Same Name, Different Parents

Use two departments with the same name. Compare a map identifying by `department_id` with one identifying by name. Choose assertions that detect erroneous merging without relying on framework error messages.

### Exercise 3: Tenant-Scoped Key

Design a `(tenantId, departmentId)` key. Write the corresponding `<id>` elements and a dataset having the same `departmentId` across two tenants. Explain why picking a single component leaves the contract incomplete.

### Exercise 4: Unordered Results

Given parent order `10, 20, 10`, analyze why `resultOrdered="true"` cannot be enabled on this data. Write an `ORDER BY` matching the chosen parent key.

### Exercise 5: Distinguishing Identity Scopes

Two different Mappers read the same department `10` using two `SqlSession`s. Explain why having `id = 10` in both does not require them to be the same Java instance, and how the data contract should be tested.

## 17. Key Takeaways

Preserving parent identity means rows describing the same parent are merged into the same node in the result graph, while different parents remain distinct. Declare identifiers that are sufficient, stable, and backed by real data in the ResultSet.

Verify parent counts, ID sets, properties, and collections for each parent. Identity in mapping does not replace correct SQL, Java equality rules, or application cache design.
