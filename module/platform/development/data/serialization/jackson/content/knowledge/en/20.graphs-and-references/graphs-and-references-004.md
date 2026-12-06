# Role of JsonManagedReference and JsonBackReference

In Java, objects often reference each other to describe parent-child relationships. For instance, a `Department` holds a list of `Employee` objects, while each `Employee` holds a reference back to its `Department`. This structure is convenient for in-memory manipulation, yet creates a reference cycle when converted to JSON.

If Jackson serializes `Department`, it enters the employee list, then from each employee goes back to the department, and then enters the employee list again. The process can repeat infinitely and result in a reference-loop error.

Jackson provides the annotation pair `@JsonManagedReference` and `@JsonBackReference` to describe the two sides of a bidirectional relationship:

- **Managed reference** is the primary side (forward link), usually the parent holding children. Jackson serializes this side like a normal property.
- **Back reference** is the reverse side (back link), usually the child pointing to the parent. Jackson does not serialize this property, and during deserialization, Jackson re-establishes the back reference to the corresponding parent object.

This annotation pair allows JSON to represent the relationship in one direction to avoid recursion while still restoring bidirectional links in the object graph after reading the JSON.

## 1. The reference cycle problem in object graphs

Suppose a department has many employees:

```java
public class Department {
    private String name;
    private List<Employee> employees = new ArrayList<>();
}
```

Each employee has a reference to the department:

```java
public class Employee {
    private String name;
    private Department department;
}
```

In memory, the relationship looks like:

```text
Department
   │
   ├── employees[0] ──> Employee A
   │                       │
   │                       └── department ──┐
   │                                        │
   └────────────────────────────────────────┘
```

If serializing the entire object graph without reference-handling rules, Jackson can follow the cycle:

```text
Department -> employees -> Employee -> department
     ^                                  |
     |                                  v
     +---------- employees <------------+
```

JSON is inherently a tree structure, whereas an object graph can contain cycles. To produce finite JSON, the application must choose how to represent the relationship: omit one direction, use object identity, or design DTOs without reference cycles.

## 2. Marking the parent side with @JsonManagedReference

`@JsonManagedReference` is placed on the property representing the primary side of the relationship. In a one-to-many relationship, this property is typically the collection holding child objects.

```java
import com.fasterxml.jackson.annotation.JsonManagedReference;

import java.util.ArrayList;
import java.util.List;

public class Department {
    private String name;

    @JsonManagedReference
    private List<Employee> employees = new ArrayList<>();

    public Department() {
    }

    public Department(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public List<Employee> getEmployees() {
        return employees;
    }

    public void setEmployees(List<Employee> employees) {
        this.employees = employees;
    }
}
```

Jackson still serializes `employees` as a normal property. Employees are included in JSON as an array. The annotation tells Jackson this is the managed side of a reference pair; it must look for the matching back reference on the child type during deserialization.

## 3. Marking the child side with @JsonBackReference

`@JsonBackReference` is placed on the property pointing back from the child object to the parent object. In the example above, `Employee.department` is the back reference:

```java
import com.fasterxml.jackson.annotation.JsonBackReference;

public class Employee {
    private String name;

    @JsonBackReference
    private Department department;

    public Employee() {
    }

    public Employee(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Department getDepartment() {
        return department;
    }

    public void setDepartment(Department department) {
        this.department = department;
    }
}
```

The `department` property is not written to JSON when serializing `Employee` through this relationship. When Jackson deserializes the `employees` list inside a `Department`, it creates each `Employee` and sets the employee's back-reference property to point to the containing `Department`.

Important point: `@JsonBackReference` does not mean the field is removed from the Java object. It only controls how Jackson handles the property in the relationship pair during JSON conversion.

## 4. Output JSON contains only the managed side

Create an object graph:

```java
Department department = new Department("Engineering");

Employee an = new Employee("An");
an.setDepartment(department);

Employee binh = new Employee("Binh");
binh.setDepartment(department);

department.setEmployees(List.of(an, binh));
```

Serialize:

```java
ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(department);
System.out.println(json);
```

The JSON has an equivalent structure:

```json
{
  "name": "Engineering",
  "employees": [
    { "name": "An" },
    { "name": "Binh" }
  ]
}
```

The `employees` property is written because it is the managed reference. Each employee's `department` property is omitted because it is the back reference. Consequently, Jackson does not traverse back up to the parent to re-serialize the entire graph.

If you serialize an `Employee` directly, the `department` back-reference property is still not written. The annotation is tied to the property, so it remains in effect even when the child object is the root of serialization.

## 5. Deserializing and restoring bidirectional links

A useful feature of this annotation pair is that Jackson can restore the back reference when reading JSON, even though the JSON does not contain the reverse property.

```java
String json = """
        {
          "name": "Engineering",
          "employees": [
            { "name": "An" },
            { "name": "Binh" }
          ]
        }
        """;

Department restored = mapper.readValue(json, Department.class);

Employee first = restored.getEmployees().get(0);
System.out.println(first.getName()); // An
System.out.println(first.getDepartment().getName()); // Engineering
System.out.println(first.getDepartment() == restored); // true
```

During deserialization, Jackson reads `Department`, creates the `Employee` list, and assigns each employee's back reference to the exact parent instance. The `==` comparison demonstrates that the employee points to the exact `Department` object just created, not another copy.

This is especially useful when business logic after deserialization needs to navigate from child to parent even though the JSON only represents the parent-to-child direction.

## 6. Pairing via reference names

By default, `@JsonManagedReference` and `@JsonBackReference` use the reference name `defaultReference`. This suffices for a single relationship pair in a simple data type.

When a class has multiple bidirectional relationships, give each pair a distinct name. The `value` of the managed reference and the back reference must match.

For example, a `Project` has a list of tasks, while each task points back to the project:

```java
public class Project {
    @JsonManagedReference("project-tasks")
    private List<Task> tasks = new ArrayList<>();
}
```

```java
public class Task {
    @JsonBackReference("project-tasks")
    private Project project;
}
```

The name `project-tasks` links both sides of the same relationship. If the names do not match, Jackson cannot find the right managed reference to set the back reference, and deserialization may fail with an error.

### 6.1. Example of multiple reference pairs on one type

Suppose `Task` has a containing project and an employee responsible for executing it. Each relationship has its own name:

```java
public class Project {
    @JsonManagedReference("project-tasks")
    private List<Task> tasks = new ArrayList<>();
}
```

```java
public class Employee {
    @JsonManagedReference("employee-tasks")
    private List<Task> assignedTasks = new ArrayList<>();
}
```

```java
public class Task {
    @JsonBackReference("project-tasks")
    private Project project;

    @JsonBackReference("employee-tasks")
    private Employee assignee;
}
```

Here there are two independent pairs:

- `Project.tasks` ↔ `Task.project` via the name `project-tasks`.
- `Employee.assignedTasks` ↔ `Task.assignee` via the name `employee-tasks`.

Naming helps Jackson and code readers distinguish links. Avoid letting multiple pairs share `defaultReference` if that could cause ambiguity or conflicts.

## 7. Direction of managed and back references

The annotation names can be confusing if you only look at database relationships. Determine the JSON direction you want to serialize:

```text
Department (parent)
     |
     | @JsonManagedReference
     v
Employee (child)
     ^
     | @JsonBackReference
     |
Department
```

Common convention:

| Relationship side | Annotation | During serialization | During deserialization |
| --- | --- | --- | --- |
| Parent → Child | `@JsonManagedReference` | Written like a normal property | Read; children receive back reference to parent |
| Child → Parent | `@JsonBackReference` | Not written | Set from the corresponding managed parent |

The managed reference is the side included in JSON. The back reference is the side restored in the object graph. Choose direction based on the desired JSON structure, not purely on database table names or foreign-key direction.

## 8. Limitations of @JsonBackReference

A back reference is designed for a single property pointing to a parent object. A property annotated with `@JsonBackReference` should not be a collection, map, or array; container types belong on the managed side. A valid example is typically `Employee.department` of type `Department`, while `Department.employees` has type `List<Employee>`.

Furthermore, a back reference must have a corresponding managed reference on the parent type. If Jackson cannot find a matching pair, deserialization may report an error about a missing or invalid back reference.

The two annotations are also not a general mechanism for representing arbitrary object graphs. They work best for bidirectional relationships with one clear primary direction, such as parent-child or owner-items. If a child object has multiple independent parents, or the same object is shared across multiple graph branches, the managed/back model may fail to express the identity of the entire graph accurately.

## 9. Comparison with @JsonIgnore

A simple way to avoid loops is to ignore the back-pointing property:

```java
public class Employee {
    private String name;

    @JsonIgnore
    private Department department;
}
```

`@JsonIgnore` also prevents Jackson from serializing/deserializing that property according to default ignore rules. However, when deserializing `Department` along with its employee list, Jackson does not automatically restore `Employee.department` to the parent like the managed/back reference pair does.

Comparison:

| Criterion | `@JsonIgnore` | `@JsonManagedReference` / `@JsonBackReference` |
| --- | --- | --- |
| Purpose | Ignore a specific property | Describe a bidirectional link pair |
| Prevents serialization loop | Yes, if one side is ignored | Yes, by writing only the managed side |
| Restores reverse link on deserialization | Does not restore automatically | Yes, back reference is set from the managed parent |
| Multiple relationship pairs | No pairing mechanism | Can assign distinct names via `value` |

If you just want to omit a field from JSON in both directions, `@JsonIgnore` is simpler. If you want JSON to contain only one direction while the deserialized objects still retain a bidirectional relationship, the managed/back pair is more suitable.

## 10. Comparison with @JsonIdentityInfo

`@JsonIdentityInfo` solves reference cycles differently: attaching an object ID so subsequent occurrences of the same object can be represented by an identity reference instead of re-serializing the entire object.

Conceptual example:

```json
{
  "id": 1,
  "name": "Engineering",
  "employees": [
    {
      "id": 10,
      "name": "An",
      "department": 1
    }
  ]
}
```

The exact JSON shape depends on the identity generator configuration, ID property, and how Jackson handles the first appearance of an object. The idea is that objects with identity are referenced by ID, enabling representation of graphs with shared objects or more links than a simple one-way model.

| Need | Typically suitable mechanism |
| --- | --- |
| Bidirectional parent-child, JSON only needs parent → child | `@JsonManagedReference` / `@JsonBackReference` |
| Omit a property completely from JSON | `@JsonIgnore` |
| Represent object graph with identity and repeated references | `@JsonIdentityInfo` |
| API needs custom response structure, avoiding entity graph exposure | Dedicated DTOs for request/response |

No annotation automatically replaces API design. If a graph is complex, dedicated DTOs usually make the JSON contract easier to control than raw ORM entities.

## 11. Complete example with named references

A more complete example using explicit reference names:

```java
import com.fasterxml.jackson.annotation.JsonBackReference;
import com.fasterxml.jackson.annotation.JsonManagedReference;

import java.util.ArrayList;
import java.util.List;

public class Department {
    private String code;
    private String name;

    @JsonManagedReference("department-employees")
    private List<Employee> employees = new ArrayList<>();

    public Department() {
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

    public List<Employee> getEmployees() {
        return employees;
    }

    public void setEmployees(List<Employee> employees) {
        this.employees = employees;
    }
}

public class Employee {
    private String employeeId;
    private String name;

    @JsonBackReference("department-employees")
    private Department department;

    public Employee() {
    }

    public String getEmployeeId() {
        return employeeId;
    }

    public void setEmployeeId(String employeeId) {
        this.employeeId = employeeId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Department getDepartment() {
        return department;
    }

    public void setDepartment(Department department) {
        this.department = department;
    }
}
```

Creating data:

```java
Department department = new Department();
department.setCode("ENG");
department.setName("Engineering");

Employee employee = new Employee();
employee.setEmployeeId("E-100");
employee.setName("An");
employee.setDepartment(department);

department.setEmployees(List.of(employee));
```

Serializing and deserializing:

```java
ObjectMapper mapper = new ObjectMapper();

String json = mapper.writeValueAsString(department);

Department copy = mapper.readValue(json, Department.class);
Employee restoredEmployee = copy.getEmployees().get(0);

if (restoredEmployee.getDepartment() != copy) {
    throw new IllegalStateException("Back reference was not restored");
}
```

The JSON contains only `Department` and its employee list. After deserialization, `restoredEmployee.getDepartment()` points to the exact `copy` instance.

In illustrative examples, each class should be placed in its own Java file in real source code. Explicit getters/setters and no-arg constructors are shown to illustrate how Jackson instantiates objects and binds relationships.

## 12. Notes when using with JPA/Hibernate

ORM entities often have bidirectional relationships, such as `@OneToMany` and `@ManyToOne`. When serializing entities directly, reference cycles can appear just like the `Department`/`Employee` example.

The `@JsonManagedReference`/`@JsonBackReference` pair can be placed alongside ORM annotations on the corresponding properties, but keep in mind:

- Jackson annotations only control JSON serialization/deserialization; they do not replace JPA mappings.
- `@JsonManagedReference` does not automatically establish business relationships across all entity-creation flows; it only handles the reference pair during Jackson deserialization.
- Entities with lazy proxies or unloaded collections can trigger unintended queries or closed-session errors during serialization.
- You should not accept entities directly from requests if clients might alter sensitive relationships; DTOs and services are usually better suited for controlling data.
- `toString()`, `equals()`, and `hashCode()` methods generated by Lombok or hand-written code may still traverse reference cycles; Jackson annotations do not prevent those loops.

If using Lombok, inspect `@Data` or `@ToString` on both sides of the relationship. You may need to exclude the back-reference field from `toString`, `equals`, or `hashCode` according to your domain design.

## 13. Common errors

| Symptom | Possible cause | Solution |
| --- | --- | --- |
| Serialization still recurses | Annotation placed on wrong side, or serialized property is not part of the configured pair | Place managed on the written side, back on the reverse-pointing property |
| Deserialization reports back reference not found | `value` names between the two annotations do not match, or matching pair is missing | Use the same name for managed/back reference |
| Back reference is not restored | Back property not recognized by Jackson / missing matching managed property | Check visibility, accessors, reference name, and property type |
| Trying to put `@JsonBackReference` on a `List` | Back property is a container, not a single parent object | Place managed on the collection, back on the child's single property |
| A child has multiple reverse relationships | Sharing default name, or model is not a simple parent-child relationship | Name each pair separately or consider `@JsonIdentityInfo`/DTOs |
| Lombok `toString()` still recurses | Jackson annotations do not affect `toString()` | Exclude relationship field from `toString()` or define method manually |

When investigating, verify the root object, serialized property direction, reference name, and Java type of the back property. Do not add annotations randomly until the error disappears; understand which pair represents which relationship.

## 14. Process for choosing and configuring a reference pair

1. Identify the JSON root object and the relationship direction you want to emit.
2. Choose the primary property to be written, typically the parent holding the child collection.
3. Annotate the primary property with `@JsonManagedReference`.
4. Annotate the child's reverse-pointing property with `@JsonBackReference`.
5. If there are multiple relationships, give each pair a distinct `value` and ensure names match.
6. Test serialization to verify JSON no longer loops.
7. Deserialize back and check that the child points to the exact parent instance.
8. If the object graph has shared identity or multiple complex links, evaluate `@JsonIdentityInfo` or dedicated DTOs.

## 15. Summary notes

- `@JsonManagedReference` marks the primary side of a bidirectional relationship; this property is serialized normally.
- `@JsonBackReference` marks the reverse-pointing side; this property is not serialized and is restored by Jackson during deserialization via the corresponding managed reference.
- By default both annotations use the name `defaultReference`; when multiple pairs exist, set distinct `value` names and match them accurately.
- Managed reference is typically placed on the parent-side collection; back reference must be a single property pointing to the parent, not a collection/map/array.
- The annotation pair avoids loops by representing only one direction in JSON while preserving the bidirectional relationship in the object graph after reading.
- `@JsonIgnore` omits a property but does not automatically restore the reverse link.
- `@JsonIdentityInfo` is better suited when representing object identity and complex repeated references.
- Jackson annotations do not replace JPA relationships, do not control `toString()`/`equals()`/`hashCode()`, and do not replace DTO design for APIs.

When an object graph has a bidirectional parent-child relationship, decide which direction should appear in JSON. Place `@JsonManagedReference` on that direction and `@JsonBackReference` on the opposite direction. Jackson will serialize one side to avoid recursion, then re-establish the parent reference upon deserialization, keeping the JSON structure clean while preserving necessary links in the Java object graph.