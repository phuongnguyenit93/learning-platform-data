# Overriding Association Mappings in Embedded Objects with @AssociationOverride

## 1. Why Override Association Mappings?

In Jakarta Persistence (JPA), an **embeddable value type** lets you group a cohesive set of attributes into a reusable Java class. Instead of putting every attribute directly on the entity, you declare an **@Embeddable** class and embed it into an entity with **@Embedded**.

An embedded object can contain not only basic fields such as `String`, `LocalDate`, or `BigDecimal`, but also **associations to other entities**, such as a **@ManyToOne** to an assigned staff member or a **@OneToOne** to a profile entity. When embedding that object in different places, each site may need a different **foreign key column name** or **join table**.

For example, the same **Assignment** value type describes "assignee and note," yet the **WorkItem** entity needs to store two roles:

- Primary assignee in column **primary_assignee_id**.
- Backup assignee in column **backup_assignee_id**.

If both use the embeddable's default **assignee_id** mapping, they would contend for the same column. If you only rename the note column without changing the foreign key, the association still maps incorrectly. JPA provides **@AssociationOverride** and **@AssociationOverrides** to handle this situation.

> **Core idea:** keep the Java model of the embeddable type intact, while reassigning *where the relationship is stored* at each usage site. Overriding an association mapping does not create a new entity for the embedded object and does not change the relationship type itself.

## 2. Reviewing @Embeddable, @Embedded, and Associations Inside Value Types

Consider a value type describing a task assignment:

~~~java
package com.example.work;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;

@Embeddable
public class Assignment {

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "assignee_id", nullable = false)
    private StaffMember assignee;

    @Column(name = "assignment_note", length = 200)
    private String note;

    protected Assignment() {
        // JPA requires an appropriate no-arg constructor.
    }

    public Assignment(StaffMember assignee, String note) {
        this.assignee = assignee;
        this.note = note;
    }

    public StaffMember getAssignee() {
        return assignee;
    }

    public String getNote() {
        return note;
    }
}
~~~

In this example:

1. **Assignment** is **@Embeddable**, not **@Entity**. It declares no primary key of its own and does not have its own table by default.
2. The **assignee** field is a **@ManyToOne** association to the **StaffMember** entity; the mapping expects an **assignee_id** foreign key column on the table of the entity containing `Assignment`.
3. The **note** field is a basic attribute and defaults to the **assignment_note** column of the containing table.
4. The embedded object is part of the owning entity's state. When that entity is managed, the attributes of the embedded object participate in the persistence context and synchronization according to the mapping.

A minimal target entity:

~~~java
package com.example.work;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "staff_members")
public class StaffMember {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    protected StaffMember() {}

    public StaffMember(String fullName) {
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }
}
~~~

If an entity embeds **Assignment** only once, the default mapping may suffice:

~~~java
@Entity
public class WorkItem {
    @Id
    private Long id;

    @Embedded
    private Assignment assignment;
}
~~~

However, when the same embeddable type appears on multiple fields, foreign key column names or basic column names usually need to be differentiated. That is where override annotations are used.

### 2.1. An Embedded Object Has No Independent Identity

Unlike **StaffMember**, an **Assignment** has no separate JPA identifier managed as an entity. Multiple `WorkItem` instances can point to the same `StaffMember`; each `WorkItem` having an `Assignment` simply describes the role of `StaffMember` in that work item.

~~~text
StaffMember (entity, has ID)
        ^
        | many WorkItems can reference
        |
WorkItem (entity, has ID)
  |
  +-- primaryAssignment (Assignment: embedded value)
  |       +-- assignee ----> StaffMember
  |       +-- note
  |
  +-- backupAssignment (Assignment: embedded value)
          +-- assignee ----> StaffMember
          +-- note
~~~

The embedded objects do **not** generate two separate `Assignment` rows. Their columns are mapped into `WorkItem`'s storage according to JPA rules.

## 3. Annotations Used to Override Association Mappings

### 3.1. @AssociationOverride

**@AssociationOverride** lets you override a previously defined **association mapping**, typically an association inside an **@Embeddable** or inherited from a **@MappedSuperclass**.

A typical declaration:

~~~java
@Embedded
@AssociationOverride(
    name = "assignee",
    joinColumns = @JoinColumn(
        name = "primary_assignee_id",
        nullable = false
    )
)
private Assignment primaryAssignment;
~~~

Components:

| Component | Meaning |
|---|---|
| **name** | Name of the association attribute to override inside the embeddable type, relative to where the annotation is applied |
| **joinColumns** | One or more **@JoinColumn** annotations describing the foreign key column(s) of the association |
| **joinTable** | **@JoinTable** describing the join table when the association is stored via an intermediary table |

**joinColumns** and **joinTable** are two different mapping approaches; choose the one matching the association and schema, and do not declare both simultaneously for the same override.

In the example above, **name = "assignee"** refers to the **Java attribute name inside `Assignment`**, whereas **name = "primary_assignee_id"** inside `@JoinColumn` is the **SQL column name** on the table holding `WorkItem`. Distinguishing these two kinds of names is critical.

### 3.2. @AssociationOverrides

**@AssociationOverrides** is used when you need to declare **multiple @AssociationOverride** annotations at the same site:

~~~java
@Embedded
@AssociationOverrides({
    @AssociationOverride(
        name = "requestedBy",
        joinColumns = @JoinColumn(name = "review_requested_by_id")
    ),
    @AssociationOverride(
        name = "approvedBy",
        joinColumns = @JoinColumn(name = "review_approved_by_id")
    )
})
private ApprovalParticipants reviewParticipants;
~~~

This annotation is a group of independent overrides; each **name** must point to an association attribute present in the corresponding embeddable type.

### 3.3. Difference from @AttributeOverride

**@AttributeOverride** reassigns **basic attribute column** mappings, such as `String note` to column **primary_assignment_note**:

~~~java
@AttributeOverride(
    name = "note",
    column = @Column(name = "primary_assignment_note", length = 200)
)
~~~

**@AssociationOverride** reassigns **association mappings**, such as **assignee** to foreign key **primary_assignee_id**:

~~~java
@AssociationOverride(
    name = "assignee",
    joinColumns = @JoinColumn(name = "primary_assignee_id")
)
~~~

| Attribute in @Embeddable | Appropriate Annotation | Configured Element |
|---|---|---|
| String note | @AttributeOverride | @Column |
| BigDecimal amount | @AttributeOverride | @Column |
| @ManyToOne StaffMember assignee | @AssociationOverride | @JoinColumn or appropriate join configuration |
| @OneToOne Profile profile | @AssociationOverride | Join column or join table of the association |
| @ManyToMany Set<Tag> tags | @AssociationOverride if association uses a join table | @JoinTable |

Renaming a Java attribute inside the class does not automatically update embedding-site mappings; conversely, changing `@Column` on **note** alone does not tell JPA that **assignee** must use a different foreign key column.

## 4. Complete Example: Embedding One Type Twice

This is the most common real-world scenario: **an entity has multiple data groups of the same type, each with its own foreign key**.

### 4.1. Mapping WorkItem

The **Assignment** and **StaffMember** classes were declared earlier. Now create `WorkItem` with two roles:

~~~java
package com.example.work;

import jakarta.persistence.AssociationOverride;
import jakarta.persistence.AttributeOverride;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "work_items")
public class WorkItem {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "title", nullable = false, length = 180)
    private String title;

    @Embedded
    @AssociationOverride(
        name = "assignee",
        joinColumns = @JoinColumn(
            name = "primary_assignee_id",
            referencedColumnName = "id",
            nullable = false
        )
    )
    @AttributeOverride(
        name = "note",
        column = @Column(
            name = "primary_assignment_note",
            length = 200
        )
    )
    private Assignment primaryAssignment;

    @Embedded
    @AssociationOverride(
        name = "assignee",
        joinColumns = @JoinColumn(
            name = "backup_assignee_id",
            referencedColumnName = "id",
            nullable = false
        )
    )
    @AttributeOverride(
        name = "note",
        column = @Column(
            name = "backup_assignment_note",
            length = 200
        )
    )
    private Assignment backupAssignment;

    protected WorkItem() {}

    public WorkItem(
        String title,
        Assignment primaryAssignment,
        Assignment backupAssignment
    ) {
        this.title = title;
        this.primaryAssignment = primaryAssignment;
        this.backupAssignment = backupAssignment;
    }

    public Long getId() {
        return id;
    }

    public Assignment getPrimaryAssignment() {
        return primaryAssignment;
    }

    public Assignment getBackupAssignment() {
        return backupAssignment;
    }
}
~~~

In `WorkItem`:

- Both **primaryAssignment** and **backupAssignment** share the Java type **Assignment**.
- Inside **primaryAssignment**, **assignee** is stored via foreign key **primary_assignee_id**; inside **backupAssignment**, the foreign key is **backup_assignee_id**.
- Similarly, the two **note** attributes use **primary_assignment_note** and **backup_assignment_note**, respectively.
- Both foreign keys reference the **id** column of the **staff_members** table, yet their **roles** are distinct.
- **@ManyToOne(fetch = LAZY, optional = false)** remains defined in `Assignment`. `@AssociationOverride` changes the join structure, not fetch mode or cardinality.

Here both roles are required to have an assignee; thus the example sets **nullable = false** on both foreign key columns. If the business allows the backup role to be absent, optionality/nullability must be designed consistently rather than toggling `nullable` in just one place.

### 4.2. Visualizing the Schema

An illustrative PostgreSQL schema:

~~~sql
CREATE TABLE staff_members (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE work_items (
    id BIGINT PRIMARY KEY,
    title VARCHAR(180) NOT NULL,
    primary_assignee_id BIGINT NOT NULL,
    primary_assignment_note VARCHAR(200),
    backup_assignee_id BIGINT NOT NULL,
    backup_assignment_note VARCHAR(200),
    CONSTRAINT fk_work_primary_assignee
        FOREIGN KEY (primary_assignee_id) REFERENCES staff_members(id),
    CONSTRAINT fk_work_backup_assignee
        FOREIGN KEY (backup_assignee_id) REFERENCES staff_members(id)
);
~~~

This schema illustrates the columns and foreign key constraints; **@GeneratedValue** must have corresponding ID-generation setup to execute actual INSERTs. Provider-generated SQL may vary by database, dialect, and key-generation strategy.

Notably, **there is no `Assignment` table**. `Assignment` data is flattened into columns of **work_items**, while `StaffMember` is an entity with its own table.

Example `WorkItem` row:

| id | title | primary_assignee_id | primary_assignment_note | backup_assignee_id | backup_assignment_note |
|---:|---|---:|---|---:|---|
| 501 | Release Verification | 7 | API Check | 19 | Evening Shift Cover |

When loading this `WorkItem`, JPA knows **primaryAssignment.assignee** joins via **primary_assignee_id**, while **backupAssignment.assignee** joins via **backup_assignee_id**.

### 4.3. Persisting Through the Persistence Context

Assume a valid `RESOURCE_LOCAL` **EntityManager** is active:

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    StaffMember primary = em.find(StaffMember.class, 7L);
    StaffMember backup = em.find(StaffMember.class, 19L);
    if (primary == null || backup == null) {
        throw new IllegalArgumentException("Staff member not found");
    }

    WorkItem item = new WorkItem(
        "Release Verification",
        new Assignment(primary, "API Check"),
        new Assignment(backup, "Evening Shift Cover")
    );

    em.persist(item);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

This snippet illustrates only one Unit of Work; creating and closing `EntityManager` and `EntityManagerFactory` are handled by the caller layer. JPA writes foreign keys according to the mapping of each embedded field in `WorkItem`. In this example, **primary** and **backup** are already managed entities returned by **find()**; there is no need to call `persist` on them.

Do not enable **CascadeType.PERSIST** on the staff relationship merely to avoid looking up existing staff members. Cascading carries object-lifecycle semantics and can trigger unintended operations if misused.

### 4.4. Querying with Java Attribute Paths

In JPQL, traverse relationships via **attribute paths**, not SQL column names:

~~~java
List<WorkItem> items = em.createQuery(
    """
    select w
    from WorkItem w
    where w.primaryAssignment.assignee.id = :staffId
    """,
    WorkItem.class
).setParameter("staffId", 7L)
 .getResultList();
~~~

The example uses Java 15+ text blocks. If the application uses an older Java version, replace the text block with a regular Java string. The names **primaryAssignment**, **assignee**, and **id** come from the Java mapping. The SQL generated by the provider will rely on **primary_assignee_id** as configured by `@AssociationOverride`.

You can also query by the backup role:

~~~java
List<WorkItem> backupItems = em.createQuery(
    "select w from WorkItem w " +
    "where w.backupAssignment.assignee.id = :staffId",
    WorkItem.class
).setParameter("staffId", 19L)
 .getResultList();
~~~

A common mistake is writing **w.primary_assignee_id** in JPQL; that is a column name, not a Java attribute of the entity.

## 5. @AssociationOverrides for Multiple Associations in One Embedded Object

Sometimes an embeddable type contains **two or more associations** and you want to reuse the whole group across roles.

For example:

~~~java
@Embeddable
public class ReviewParticipants {

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "requester_id")
    private StaffMember requestedBy;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "approver_id")
    private StaffMember approvedBy;

    protected ReviewParticipants() {}
}
~~~

When embedding it in another entity, we need distinct columns for both requester and approver:

~~~java
@Entity
@Table(name = "change_requests")
public class ChangeRequest {
    @Id
    private Long id;

    @Embedded
    @AssociationOverrides({
        @AssociationOverride(
            name = "requestedBy",
            joinColumns = @JoinColumn(
                name = "review_requested_by_id"
            )
        ),
        @AssociationOverride(
            name = "approvedBy",
            joinColumns = @JoinColumn(
                name = "review_approved_by_id"
            )
        )
    })
    private ReviewParticipants reviewParticipants;

    protected ChangeRequest() {}
}
~~~

Meaning:

| Java Attribute | Original Mapping in @Embeddable | Overridden Mapping |
|---|---|---|
| reviewParticipants.requestedBy | requester_id | review_requested_by_id |
| reviewParticipants.approvedBy | approver_id | review_approved_by_id |

There is still **one `ReviewParticipants`** inside `ChangeRequest`, yet it contains two associations needing overrides. Conversely, in the `WorkItem` example above, there are **two `Assignment` instances** with the same internal association; each embedding site needs its own override.

If the application uses Jakarta Persistence and a Java environment supporting repeatable annotations, you may see multiple `@AssociationOverride` annotations placed consecutively; **@AssociationOverrides** remains a clear and readable grouping syntax, especially in documentation or codebases needing consistent compatibility.

## 6. Nested Paths When an @Embeddable Contains Another @Embeddable

An embeddable can contain a deeper embeddable. When an association sits multiple levels down, `name` in **@AssociationOverride** uses a **dot-separated attribute path**.

### 6.1. Two-Level Model

Suppose an address contains a country entity reference:

~~~java
@Entity
@Table(name = "countries")
public class Country {
    @Id
    private String code;

    protected Country() {}
}

@Embeddable
public class Address {
    @Column(name = "street", length = 160)
    private String street;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "country_code", referencedColumnName = "code")
    private Country country;

    protected Address() {}
}

@Embeddable
public class DeliveryDetails {
    @Embedded
    private Address address;

    @Column(name = "delivery_note", length = 200)
    private String deliveryNote;

    protected DeliveryDetails() {}
}
~~~

The **PurchaseOrder** entity has a delivery details group:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Embedded
    @AssociationOverride(
        name = "address.country",
        joinColumns = @JoinColumn(
            name = "delivery_country_code",
            referencedColumnName = "code"
        )
    )
    @AttributeOverrides({
        @AttributeOverride(
            name = "address.street",
            column = @Column(name = "delivery_street", length = 160)
        ),
        @AttributeOverride(
            name = "deliveryNote",
            column = @Column(name = "delivery_note", length = 200)
        )
    })
    private DeliveryDetails delivery;

    protected PurchaseOrder() {}
}
~~~

Path:

~~~text
PurchaseOrder.delivery             (@Embedded DeliveryDetails)
  └── address                      (@Embedded Address)
       ├── street                  (basic attribute)
       └── country                 (@ManyToOne Country)
~~~

At the annotation site on the **delivery** field, the name **address.country** identifies the association to override, while **address.street** identifies the basic attribute. The path does **not** include the **delivery** prefix because the annotation is applied directly on that field.

When expressing the same override at the entity class level, the naming rule must reflect the path from the declaration scope, such as **delivery.address.country**. You cannot use a short name if it no longer identifies the attribute from where the annotation is placed.

### 6.2. Why Not Use SQL Column Names in the name Attribute?

Conceptually wrong example:

~~~java
@AssociationOverride(
    name = "country_code",
    joinColumns = @JoinColumn(name = "delivery_country_code")
)
~~~

In the `Address` model, **country_code** is the original column name, whereas the Java association is named **country**. Because `@AssociationOverride` needs to know **which association attribute** is being overridden, you must use **name = "address.country"** when applying it on `DeliveryDetails`. The actual target column name goes inside **@JoinColumn(name = "...")**.

## 7. Overriding with @JoinTable

For an association stored via a **join table** rather than a direct foreign key, you can specify **joinTable** inside `@AssociationOverride`.

Typically this is a **@ManyToMany** association from an embeddable type to another entity.

### 7.1. Embeddable Owning a Many-to-Many Relationship

Example of a viewer audience group:

~~~java
@Entity
@Table(name = "user_accounts")
public class UserAccount {
    @Id
    private Long id;

    protected UserAccount() {}
}

@Embeddable
public class Audience {

    @ManyToMany
    @JoinTable(
        name = "generic_audience_members",
        joinColumns = @JoinColumn(name = "owner_id"),
        inverseJoinColumns = @JoinColumn(name = "member_id")
    )
    private Set<UserAccount> members = new HashSet<>();

    protected Audience() {}

    public Set<UserAccount> getMembers() {
        return members;
    }
}
~~~

In this example, `Audience` has no primary key of its own. The join table links **the entity embedding `Audience`** to the related `UserAccount`s. If an entity needs to use `Audience` for two purposes, it can override the join table name and foreign keys for each embedded field.

### 7.2. Two Audience Groups, Two Join Tables

~~~java
@Entity
@Table(name = "campaigns")
public class Campaign {

    @Id
    private Long id;

    @Embedded
    @AssociationOverride(
        name = "members",
        joinTable = @JoinTable(
            name = "campaign_internal_members",
            joinColumns = @JoinColumn(name = "campaign_id"),
            inverseJoinColumns = @JoinColumn(name = "member_id")
        )
    )
    private Audience internalAudience = new Audience();

    @Embedded
    @AssociationOverride(
        name = "members",
        joinTable = @JoinTable(
            name = "campaign_external_members",
            joinColumns = @JoinColumn(name = "campaign_id"),
            inverseJoinColumns = @JoinColumn(name = "member_id")
        )
    )
    private Audience externalAudience = new Audience();

    protected Campaign() {}
}
~~~

Assume the remaining annotations are imported from **jakarta.persistence** and Java collections; **Set/HashSet** come from **java.util**.

Illustrative schema:

~~~sql
CREATE TABLE campaigns (
    id BIGINT PRIMARY KEY
);

CREATE TABLE user_accounts (
    id BIGINT PRIMARY KEY
);

CREATE TABLE campaign_internal_members (
    campaign_id BIGINT NOT NULL REFERENCES campaigns(id),
    member_id BIGINT NOT NULL REFERENCES user_accounts(id),
    PRIMARY KEY (campaign_id, member_id)
);

CREATE TABLE campaign_external_members (
    campaign_id BIGINT NOT NULL REFERENCES campaigns(id),
    member_id BIGINT NOT NULL REFERENCES user_accounts(id),
    PRIMARY KEY (campaign_id, member_id)
);
~~~

Here:

- **joinColumns** in **@JoinTable** specifies the column on the side of the entity containing `Audience`, i.e., **Campaign**.
- **inverseJoinColumns** specifies the column referencing the target entity, i.e., **UserAccount**.
- **name = "members"** in `@AssociationOverride` remains the Java association attribute name on `Audience`.
- **joinTable.name** serves as the dedicated SQL table name for each role.

Do not put both roles into the same join table unless the schema has an explicit role-discriminator column or rule. Using two tables in the example gives each member set independent meaning.

### 7.3. @JoinColumn or @JoinTable?

| Original Mapping | Typically Appropriate Override | Example |
|---|---|---|
| @ManyToOne holding foreign key in containing table | joinColumns | work_items.primary_assignee_id |
| @OneToOne owning foreign key in containing table | joinColumns | documents.approver_profile_id |
| @ManyToMany owning join table | joinTable | campaign_internal_members |
| Unidirectional one-to-many using a join table | joinTable | Intermediate table linking owner entity and child entities |
| Inverse association with mappedBy | Must reconsider owning side | Cannot arbitrarily switch to a separate foreign key on the inverse side |

These are common cases. In real implementations, base your choice on the **original mapping** and **relationship ownership design**; you cannot turn an inverse association into an owning one just by changing a table name in an annotation.

## 8. Multi-Column Foreign Keys

An association may reference a composite key on the target entity. In that case, **@AssociationOverride** can declare multiple **@JoinColumn** entries in the **joinColumns** array.

Suppose the customers table has a composite primary key:

~~~text
customers
  tenant_id     PK part 1
  customer_no   PK part 2
  display_name
~~~

The `Customer` entity is mapped with that composite key via **@EmbeddedId** or **@IdClass**. An embeddable holding the association:

~~~java
@Embeddable
public class CustomerLink {
    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumns({
        @JoinColumn(
            name = "customer_tenant_id",
            referencedColumnName = "tenant_id"
        ),
        @JoinColumn(
            name = "customer_no",
            referencedColumnName = "customer_no"
        )
    })
    private Customer customer;

    protected CustomerLink() {}
}
~~~

When embedded into a service ticket, we override both columns of the foreign key:

~~~java
@Embedded
@AssociationOverride(
    name = "customer",
    joinColumns = {
        @JoinColumn(
            name = "billing_tenant_id",
            referencedColumnName = "tenant_id"
        ),
        @JoinColumn(
            name = "billing_customer_no",
            referencedColumnName = "customer_no"
        )
    }
)
private CustomerLink billingCustomer;
~~~

Points to remember:

1. For composite keys, **all components** must be mapped to match the target entity's key/unique key.
2. **name** in `@JoinColumn` is the foreign key column on the table holding the association; **referencedColumnName** is the referenced column on the target entity's table.
3. Missing a component, using the wrong `referencedColumnName`, or accidentally pointing to an unsuitable column may cause the provider to fail during mapping initialization or the DB to reject DDL/DML.
4. When the schema allows nulls, understand full composite foreign key rules and domain logic; do not leave half of a key null without an explicit design.

The example above focuses on overriding **join columns**; defining the complete composite key of `Customer` is a separate identifier-mapping topic.

## 9. Placing Overrides on Field, Getter, or Entity Class

### 9.1. Overriding Directly on the @Embedded Site

The clearest approach is placing **@AssociationOverride** directly on the embedded field:

~~~java
@Embedded
@AssociationOverride(
    name = "assignee",
    joinColumns = @JoinColumn(name = "primary_assignee_id")
)
private Assignment primaryAssignment;
~~~

This annotation applies only to **the `primaryAssignment` site**. Another embedded field of the same `Assignment` type can have its own override configuration.

### 9.2. Class-Level Override on the Entity

With a class-level override, **name** must specify the full path from the entity to the association being overridden:

~~~java
@Entity
@AssociationOverride(
    name = "primaryAssignment.assignee",
    joinColumns = @JoinColumn(name = "primary_assignee_id")
)
public class WorkItem {
    @Id
    private Long id;

    @Embedded
    private Assignment primaryAssignment;

    protected WorkItem() {}
}
~~~

This example illustrates an alternative way to express placing the override on the field. Do not declare **the same override on both the class and the field** unless you have a reason and understand provider precedence rules. A large block of overrides is often easier to follow when placed near the embedded field, where the domain role is defined.

### 9.3. Respecting JPA Access Strategy

If an entity uses **field access** (e.g., `@Id` placed on a field), normally place `@Embedded`/`@AssociationOverride` on the field. If an entity uses **property access**, place the corresponding annotations on the getter:

~~~java
@Embedded
@AssociationOverride(
    name = "assignee",
    joinColumns = @JoinColumn(name = "primary_assignee_id")
)
public Assignment getPrimaryAssignment() {
    return primaryAssignment;
}
~~~

Placing annotations on the wrong side can prevent the mapping from taking effect as intended. When intentionally mixing field and property access, use **@Access** appropriately per the JPA specification.

### 9.4. Overrides Can Also Be Used with @MappedSuperclass

**@AssociationOverride** is not exclusively for `@Embeddable`. An entity inheriting from a **@MappedSuperclass** can override an association mapping declared in the superclass, such as renaming an inherited foreign key for the subclass table.

However, in the embedded value types topic, the primary use case remains **overriding from an @Embedded field or a path containing it**. Do not confuse superclass mapping with an embedded object getting its own table.

## 10. What Changes and What Stays the Same?

The scope of `@AssociationOverride` is narrower than some developers expect:

| Relationship Characteristic | Does @AssociationOverride Change It? | Proper Handling |
|---|---|---|
| Foreign key column name | Yes, via joinColumns | Set `@JoinColumn(name = ...)` |
| Referenced target column | Yes, via referencedColumnName when appropriate | Match target entity key and schema |
| Join table name | Yes, via joinTable | Set `@JoinTable(name = ...)` |
| Join table columns | Yes, via joinColumns/inverseJoinColumns of @JoinTable | Distinguish owning side and target side |
| Association type @ManyToOne, @OneToOne, @ManyToMany | No | Determined at the original relationship declaration |
| Target entity type | No | Determined by field type / `targetEntity` of original mapping |
| FetchType.LAZY or EAGER | No | Configured in the original association annotation |
| CascadeType | No | Configured in the original association annotation |
| optional on @ManyToOne/@OneToOne | No | Specified on the original association |
| orphanRemoval | No | Depends on the original association where applicable |
| Basic attribute column names inside embeddable | No | Use `@AttributeOverride` |
| Whether data is transactionally managed | No | Determined by persistence context and transactions |

This directly impacts reusable embeddable design: if usage sites require **different fetch, cascade, or optionality**, `@AssociationOverride` alone **is not enough** to express those differences. You may need to design separate embeddable types or entities, or move the association directly onto the owning entity to preserve domain rules.

### 10.1. Example with optional and nullable

Suppose inside `@Embeddable` you have:

~~~java
@ManyToOne(optional = false, fetch = FetchType.LAZY)
@JoinColumn(name = "assignee_id", nullable = false)
private StaffMember assignee;
~~~

Then one embedding site writes:

~~~java
@AssociationOverride(
    name = "assignee",
    joinColumns = @JoinColumn(
        name = "backup_assignee_id",
        nullable = true
    )
)
~~~

**nullable = true** in the join configuration expresses that the SQL column may be NULL during schema generation, yet **optional = false** in the association mapping still declares that the association requires a target entity. This configuration can create inconsistency between the Java model and the schema. When the domain calls for an optional role, adjust the overall design so `optional` and `nullable` agree.

Do not treat `@AssociationOverride` as a way to replace or override **@ManyToOne(optional = ...)**.

### 10.2. When an Association Has mappedBy

A bidirectional association has an **owning side** and an **inverse (non-owning) side**. For example, in a standard bidirectional ManyToOne/OneToMany relationship, the foreign key column resides on the ManyToOne side. Simply adding `@JoinColumn` on a **mappedBy** side does not make it the owning side.

When encountering complex mappings inside `@Embeddable`:

- Identify which entity actually stores the foreign key or join table.
- Check whether the association in the embeddable is owning-side or inverse-side.
- Place overrides on mappings that carry physical storage meaning on the owning side.
- Do not try to "fix" an inverse association by adding `@JoinColumn` contrary to the ownership design.

If the model repeatedly requires flipping ownership across embedding sites, reconsider the design rather than relying on a confusing chain of overrides.

## 11. Combining with @AttributeOverrides in Reusable Models

Embedded objects frequently contain both **value data** and **entity references**. When repeating the same embeddable type, both annotation groups may be needed:

~~~java
@Embeddable
public class ApprovalInfo {
    @Column(name = "approval_comment", length = 500)
    private String comment;

    @Column(name = "approved_at")
    private LocalDateTime approvedAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "approver_id")
    private StaffMember approver;

    protected ApprovalInfo() {}
}
~~~

An entity with two approval steps:

~~~java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "comment",
        column = @Column(name = "initial_approval_comment", length = 500)
    ),
    @AttributeOverride(
        name = "approvedAt",
        column = @Column(name = "initial_approved_at")
    )
})
@AssociationOverride(
    name = "approver",
    joinColumns = @JoinColumn(name = "initial_approver_id")
)
private ApprovalInfo initialApproval;

@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "comment",
        column = @Column(name = "final_approval_comment", length = 500)
    ),
    @AttributeOverride(
        name = "approvedAt",
        column = @Column(name = "final_approved_at")
    )
})
@AssociationOverride(
    name = "approver",
    joinColumns = @JoinColumn(name = "final_approver_id")
)
private ApprovalInfo finalApproval;
~~~

This snippet shows two fields of an entity with appropriate imports. This mapping allows reusing the `ApprovalInfo` type while keeping each step's columns clearly separated.

Relationship diagram:

~~~mermaid
flowchart TD
    A[Entity with 2 approval steps] --> B[initialApproval: ApprovalInfo]
    A --> C[finalApproval: ApprovalInfo]
    B --> D[initial_approver_id]
    B --> E[initial_approved_at / initial_approval_comment]
    C --> F[final_approver_id]
    C --> G[final_approved_at / final_approval_comment]
    D --> H[(staff_members)]
    F --> H
~~~

**@AttributeOverride** and **@AssociationOverride** complement each other; neither completely replaces the other.

## 12. Combining with Advanced Mappings

### 12.1. Embeddable Types Used in @ElementCollection

An entity can hold a collection of embeddables in an **@ElementCollection**. In that case, each embeddable's data normally lives in a collection table; entity associations inside the embeddable are also subject to the corresponding mapping rules.

Conceptual example:

~~~java
@Embeddable
public class ContactRole {
    @ManyToOne
    @JoinColumn(name = "staff_id")
    private StaffMember staff;

    @Column(name = "role_name", length = 60)
    private String roleName;

    protected ContactRole() {}
}

@Entity
public class Project {
    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "project_contact_roles",
        joinColumns = @JoinColumn(name = "project_id")
    )
    @AssociationOverride(
        name = "staff",
        joinColumns = @JoinColumn(name = "contact_staff_id")
    )
    private Set<ContactRole> contacts = new HashSet<>();

    protected Project() {}
}
~~~

Here, **project_contact_roles** is the collection table holding `ContactRole` embedded values; the **contact_staff_id** column in this table references `staff_members`. Depending on association type and mapping location, certain collection-valued relationships inside embeddables are restricted by the specification, so do not assume arbitrary relationship graphs can be placed freely inside `@ElementCollection`.

Notably, **@ElementCollection** stores embedded values, whereas **@OneToMany** manages a collection of entities with their own identities. The two differ in lifecycle and keys.

### 12.2. Do Not Confuse with @EmbeddedId

**@EmbeddedId** uses an embeddable as an entity's **composite identifier**. Rules for classes used as embedded IDs are stricter than for ordinary value objects. Do not place arbitrary associations inside an embedded ID and expect to adjust joins with `@AssociationOverride`. When mapping composite keys linked to entities, consult identifier rules and **@MapsId** for the specific model.

### 12.3. Not Every Association Inside an Embeddable Needs an Override

If there is only one embedded site and the default join names fit the DB, you can keep:

~~~java
@Embedded
private Assignment assignment;
~~~

Overrides are useful when renaming foreign keys/join tables, mapping to a legacy schema, or distinguishing multiple reuse sites. Do not add annotations merely to lengthen code.

## 13. Impact on Transactions, Cascading, and Lazy Loading

`@AssociationOverride` changes **how JPA knows where an association is stored**, not how the persistence context operates.

When `WorkItem` is managed:

~~~java
WorkItem item = em.find(WorkItem.class, 501L);
StaffMember primary = item.getPrimaryAssignment().getAssignee();
StaffMember backup = item.getBackupAssignment().getAssignee();
~~~

If the two `StaffMember`s differ, JPA can use the two declared foreign keys separately. With **fetch = LAZY**, reading the target object may trigger provider queries or proxy initialization when needed; whether a query fires immediately on the getter depends on the provider, entity state in context, and fetch strategy.

Several points to avoid confusing:

1. **Overrides do not start transactions.** Transactions are managed by `EntityTransaction`, JTA, or a framework's transaction manager.
2. **Overrides do not cause immediate flushing.** Dirty checking and flushing still follow persistence context lifecycle rules.
3. **Overrides do not enable cascading.** If `@ManyToOne` has no cascade, persisting `WorkItem` does not automatically persist a new unmanaged `StaffMember`.
4. **Overrides do not change fetch mode.** If the original association is `EAGER`, changing the join column does not make it `LAZY`; if it is `LAZY`, use the entity within a context capable of loading the association when needed.
5. **Overrides do not migrate old DB data.** If both roles previously shared one column, splitting into two columns requires migrations and data-movement rules.

For example, changing the primary assignee via a new `Assignment`:

~~~java
tx.begin();

WorkItem item = em.find(WorkItem.class, 501L);
StaffMember replacement = em.find(StaffMember.class, 30L);

if (item == null || replacement == null) {
    throw new IllegalArgumentException("Missing data");
}

// Assumes WorkItem has an appropriate setPrimaryAssignment method.
item.setPrimaryAssignment(
    new Assignment(replacement, "Handed over to morning shift")
);

tx.commit();
~~~

When `WorkItem` is managed and the transaction commits cleanly, the provider tracks the state of the embedded `Assignment` to update **primary_assignee_id** and **primary_assignment_note**. The **backup_assignee_id** column does not need to change under this business logic. However, the ORM may emit an SQL UPDATE with a specific set of columns depending on implementation; do not depend on exact SQL shape unless guaranteed by specification.

## 14. Handling Schema Changes in Real Projects

Overriding mappings often accompanies table design changes. Verify **which columns currently exist**, which constraints apply, and how legacy data should be handled.

Suppose `work_items` originally had only:

~~~sql
assignee_id BIGINT,
assignment_note VARCHAR(200)
~~~

After adding primary and backup assignees, the application needs:

~~~sql
primary_assignee_id BIGINT,
primary_assignment_note VARCHAR(200),
backup_assignee_id BIGINT,
backup_assignment_note VARCHAR(200)
~~~

Typical rollout workflow:

1. Decide whether historical **assignee_id** data maps to **primary_assignee_id** or another role.
2. Add the new columns in schema migrations (Flyway, Liquibase, or equivalent).
3. Migrate data according to business rules; determine backup values if needed.
4. Add foreign keys and appropriate `NOT NULL` constraints once data satisfies the requirements.
5. Update JPA mappings with `@AssociationOverride` and `@AttributeOverride`.
6. Execute compatible rollouts between application versions and schema if the system requires rolling deployment.

Do not assume that changing **@JoinColumn(name = "...")** in code renames existing DB columns in production. JPA/provider schema generation differs from versioned migration tooling; automatic schema updates do not guarantee data migration or constraint enforcement aligned with business intent.

### 14.1. Working with Existing Databases

Against a legacy schema, associations may use varying column names:

~~~text
orders.approved_by_user_id
refunds.authorized_staff_id
receipts.checked_by_id
~~~

The same `ApprovalInfo` embeddable referencing `StaffMember` can be used, but **@AssociationOverride** must be placed on each entity to match column names, provided the business semantics and original association options are compatible.

This is a major benefit of embedded value types: **reusing Java structure without forcing all SQL tables to share identical column names**.

## 15. Common Pitfalls and Fixes

### 15.1. Two Embedded Fields Sharing the Same Foreign Key Name

~~~java
@Embedded
private Assignment primaryAssignment;

@Embedded
private Assignment backupAssignment;
~~~

Because `Assignment` declares **@JoinColumn(name = "assignee_id")**, both fields map to **assignee_id**. The provider may detect a mapping conflict or exhibit unintended behavior.

**Fix:** add separate `@AssociationOverride` on each field to yield **primary_assignee_id** and **backup_assignee_id**; also use `@AttributeOverride` for colliding basic columns.

### 15.2. Using @AttributeOverride for an Association

Incorrect example:

~~~java
@AttributeOverride(
    name = "assignee",
    column = @Column(name = "primary_assignee_id")
)
~~~

**assignee** is `@ManyToOne`, not a basic attribute; use **@AssociationOverride** with **@JoinColumn**.

### 15.3. Using @AssociationOverride for a String

Incorrect example:

~~~java
@AssociationOverride(
    name = "note",
    joinColumns = @JoinColumn(name = "primary_note")
)
~~~

**note** is a `String` mapped with `@Column`, not an association. It requires **@AttributeOverride**.

### 15.4. Wrong Value in name

In the `Assignment` embeddable, the property is **assignee**, yet code writes:

~~~java
@AssociationOverride(
    name = "assignee_id",
    joinColumns = @JoinColumn(name = "primary_assignee_id")
)
~~~

The first name points to an SQL column, whereas the API requires the Java attribute name. Fix it to **name = "assignee"**.

### 15.5. Forgetting the Path in Nested Embeddables

If `DeliveryDetails` contains `Address` and `Address` contains `Country`, declarations on **delivery** must target **address.country**. Writing **country** is insufficient to locate the nested association inside `Address`.

### 15.6. Configuring @JoinTable with Mismatched Join Table Columns

For ManyToMany associations, distinguish:

- Join table name.
- Join column referencing the owning entity.
- Inverse join column referencing the target entity.

Swapping the two sides or having both embedded fields share one join table without role differentiation can mix data or cause foreign key errors. Check DDL, join table keys, and ownership roles in the original mapping.

### 15.7. Expecting Overrides to Change optional/fetch/cascade

**@AssociationOverride** has no parameters to override `@ManyToOne(optional)`, `fetch`, or `cascade`. When embedding sites require different strategies, consider splitting value types or placing the associations directly on each entity.

### 15.8. Using Column Names in JPQL

Invalid path syntax:

~~~sql
select w from WorkItem w where w.primary_assignee_id = :id
~~~

Correct:

~~~sql
select w from WorkItem w where w.primaryAssignment.assignee.id = :id
~~~

JPQL uses **Java attribute names**. The column name **primary_assignee_id** belongs only in mappings or native SQL.

### 15.9. Misunderstanding Stale Data in the Persistence Context

After updating foreign keys via native SQL, a managed `WorkItem` may still hold the old `Assignment` object. `@AssociationOverride` does not make the persistence context refresh itself. When mixing JPA with bulk updates or native DML, handle flush, refresh, and clear appropriately for the transaction.

### 15.10. Relying on Provider-Generated DDL

Annotations can assist schema generation, yet constraint naming, quoting, data types, and SQL ordering can vary across Hibernate, EclipseLink, and database engines. For production applications, control schemas through migrations and verify corresponding foreign keys exist.

## 16. Guide to Designing Association Mappings in Embeddables

Before writing `@AssociationOverride`, answer these questions in order:

**Step 1: Verify whether reusing the embeddable makes sense.** Does it represent a cohesive value group? If it is purely an independent association and each usage needs different cascade/fetch/optional settings, putting the association directly on the entity may be clearer.

**Step 2: Identify the association attribute inside @Embeddable.** For example, **assignee**, **approver**, **country**, **members**. This is the name placed in `name` of `@AssociationOverride` (or a dot-separated path when nested).

**Step 3: Identify the owning side and storage form.** For foreign-key-owning associations, use **joinColumns**; for join-table associations, use **joinTable**. Do not force new joins onto an inverse side when the original mapping disallows it.

**Step 4: List physical columns per site.** The same `Assignment` may appear at **primaryAssignment** and **backupAssignment**; each site must have matching join columns and basic columns.

**Step 5: Ensure consistent constraints.** Check optionality, nullability, target key references, composite keys, unique constraints, and related entity lifecycles.

**Step 6: Verify compatibility with existing schemas.** JPA mappings do not migrate legacy data or resolve existing column collisions automatically. Design migrations explicitly before deployment.

**Step 7: Write JPQL using entity paths.** Test queries traversing embedded attributes and associations such as **workItem.primaryAssignment.assignee**.

## 17. Self-Practice Exercises

### Exercise 1: Two Addresses, Two Countries

Given the embeddable class:

~~~java
@Embeddable
public class PostalAddress {
    @Column(name = "street")
    private String street;

    @ManyToOne
    @JoinColumn(name = "country_id")
    private Country country;

    protected PostalAddress() {}
}
~~~

A `Customer` entity embeds **billingAddress** and **shippingAddress**. The schema expects:

| Role | Street Column | Country Foreign Key |
|---|---|---|
| billingAddress | billing_street | billing_country_id |
| shippingAddress | shipping_street | shipping_country_id |

**Task:** add the required override annotations.

Illustrative solution (two fields in entity `Customer`):

~~~java
@Embedded
@AttributeOverride(
    name = "street",
    column = @Column(name = "billing_street")
)
@AssociationOverride(
    name = "country",
    joinColumns = @JoinColumn(name = "billing_country_id")
)
private PostalAddress billingAddress;

@Embedded
@AttributeOverride(
    name = "street",
    column = @Column(name = "shipping_street")
)
@AssociationOverride(
    name = "country",
    joinColumns = @JoinColumn(name = "shipping_country_id")
)
private PostalAddress shippingAddress;
~~~

The solution uses `@AttributeOverride` for **street** and `@AssociationOverride` for **country**. If `Country` has a primary key other than the default ID column, configure `referencedColumnName` accordingly.

### Exercise 2: Overriding a Nested Association

Given the model:

~~~text
Invoice
 └── paymentDetails (@Embedded PaymentDetails)
      └── authorization (@Embedded Authorization)
           └── approvedBy (@ManyToOne UserAccount)
~~~

The foreign key column on the `Invoice` table must be named **payment_approved_by_id**. Placing the annotation on the **paymentDetails** field, what must the `name` value be?

**Answer:**

~~~java
@Embedded
@AssociationOverride(
    name = "authorization.approvedBy",
    joinColumns = @JoinColumn(name = "payment_approved_by_id")
)
private PaymentDetails paymentDetails;
~~~

The path begins at **PaymentDetails**, because the annotation is applied directly on **paymentDetails**.

### Exercise 3: Two Member Sets

An embeddable class **Audience** has a **@ManyToMany members** association. The `Campaign` entity has **internalAudience** and **externalAudience**.

**Question:** Use **joinColumns** or **joinTable** to specify the two tables **campaign_internal_members** and **campaign_external_members**?

**Answer:** Use **joinTable** inside `@AssociationOverride` for each embedded site. Inside `@JoinTable`, properly configure **name**, **joinColumns**, and **inverseJoinColumns**. `joinColumns` directly on `@AssociationOverride` does not express a join table name.

### Exercise 4: Identifying Configuration That Overrides Cannot Solve

An embeddable has:

~~~java
@ManyToOne(fetch = FetchType.EAGER, optional = false)
@JoinColumn(name = "manager_id", nullable = false)
private StaffMember manager;
~~~

On one entity, a developer wants this association to become **LAZY** and **optional = true**, while only being allowed to change annotations at the `@Embedded` site.

**Answer:** `@AssociationOverride` only changes join mapping, not **fetch** or **optional**. Either redesign the embeddable/association or adjust the original mapping to suit the use cases.

### Exercise 5: Two-Column Foreign Key

Target entity `Customer` has a composite key **tenant_id** and **customer_no**. When embedding `CustomerLink` into `Invoice`, the two foreign key columns must be named **invoice_tenant_id** and **invoice_customer_no**.

**Solution:**

~~~java
@AssociationOverride(
    name = "customer",
    joinColumns = {
        @JoinColumn(
            name = "invoice_tenant_id",
            referencedColumnName = "tenant_id"
        ),
        @JoinColumn(
            name = "invoice_customer_no",
            referencedColumnName = "customer_no"
        )
    }
)
~~~

The `CustomerLink` association and `Customer` composite key must still be mapped consistently with the target key structure.

## 18. Quick Reference Table

| Need | Mapping Approach |
|---|---|
| Rename foreign key column of an association inside `@Embeddable` | `@AssociationOverride(name = "...", joinColumns = @JoinColumn(...))` |
| Override multiple associations at one embedded site | `@AssociationOverrides({...})` |
| Rename String, BigDecimal, LocalDate column inside `@Embeddable` | `@AttributeOverride(name = "...", column = @Column(...))` |
| Change join table name of a ManyToMany association | `@AssociationOverride(..., joinTable = @JoinTable(...))` |
| Association inside a nested embeddable | Use dot-separated attribute path, e.g., `address.country` |
| Two embedded fields of the same type and association | Each field gets its own column or join-table override |
| Association with a composite foreign key | Declare multiple `@JoinColumn`s with matching `referencedColumnName` |
| Need to change fetch, cascade, optional, or cardinality | Change design or original association declaration; `@AssociationOverride` cannot do this |
| Query along an overridden association | Use JPQL with Java attribute names, e.g., `w.primaryAssignment.assignee.id` |
| Production schema already has different columns | Configure overrides to match schema and manage migrations if needed |

**Overriding association mappings in embedded objects** enables reusing an **@Embeddable** class containing entity associations while still mapping the right foreign keys or join tables at every usage site. Accurately identify **the association attribute**, **the owning side**, **join structure**, **nested paths**, and **schema constraints**. By clearly distinguishing `@AssociationOverride` from `@AttributeOverride`, you can design reusable value objects while keeping database mappings transparent and consistent.
