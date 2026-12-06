# @OneToOne with a unique foreign key or shared primary key

In Hibernate ORM, `@OneToOne` represents a **single-valued one-to-one association** between two entities: each record on side A relates to at most one record on side B, and vice versa. For example, an account can have a personal profile, or a customer can have a notification preferences record.

Importantly, **a one-to-one relationship in Java is not enforced solely by the property type**. Two entities can declare `@OneToOne` while data in the database still duplicates if proper keys or constraints are missing. A one-to-one relationship is typically stored using one of two structures:

- **Unique foreign key:** the secondary table has its own primary key; its foreign key column points to the primary table and has a `UNIQUE` constraint.
- **Shared primary key:** the primary key of the secondary table is also the foreign key to the primary table; in JPA/Hibernate, `@MapsId` is commonly used to map this derived identifier.

Both choices look similar when accessing Java objects, but they differ in schema, identity, persisting/deleting data, changing owners, and association loading performance. This lesson analyzes each approach, starting from relational constraints and moving to Hibernate mapping.

## 1. Where is a one-to-one relationship actually constrained?

Suppose we have these tables:

```text
users                         user_profiles
+----+----------+             +-----+--------------+---------+
| id | username |             | id  | display_name | user_id |
+----+----------+             +-----+--------------+---------+
| 10 | alice    |             | 500 | Alice        | 10      |
| 20 | bob      |             +-----+--------------+---------+
+----+----------+
```

`user_profiles.user_id` is a foreign key to `users.id`. Without `UNIQUE` on `user_id`, the database could still store both:

| profile.id | profile.user_id |
|---:|---:|
| 500 | 10 |
| 501 | 10 |

In that case, one user has two profiles even though Java declares `@OneToOne`. Therefore, the foreign key must be constrained as unique if the structure is to guarantee cardinality:

```sql
alter table user_profiles
add constraint uk_user_profiles_user unique (user_id);
```

From the database perspective:

- `FOREIGN KEY` guarantees that the `user_id` value references a valid user.
- `UNIQUE(user_id)` guarantees that no two profiles reference the same user.
- `NOT NULL(user_id)` guarantees that a profile must belong to a user.
- `PRIMARY KEY(profile.id)` guarantees that each profile has its own identifier.

A **shared primary key** achieves uniqueness by making `user_id` simultaneously the `PRIMARY KEY` of the profile, so no separate `profile.id` primary key is needed.

```mermaid
flowchart LR
    subgraph FK["Unique foreign key"]
      U["users\nid PK"]
      P["user_profiles\nid PK\nuser_id FK UNIQUE"]
      P -->|"user_id → id"| U
    end
    subgraph SPK["Shared primary key"]
      C["customers\nid PK"]
      S["customer_settings\ncustomer_id PK + FK"]
      S -->|"customer_id → id"| C
    end
```

## 2. Distinguishing owning side, inverse side, and parent

In Hibernate, relationships can be **unidirectional** or **bidirectional**.

The **owning side** is the side that declares the database link, usually containing `@JoinColumn`. Changing the reference on the owning side determines the FK value written upon flush.

The **inverse side** is the side that declares `mappedBy` so Hibernate understands it is the reverse view of the **same relationship**, rather than a new relationship. `mappedBy` holds the **Java property name** on the owning side, not the SQL column name.

**Parent and child** reflect business meaning and lifecycle: for instance, account is the parent and profile is the child. These terms do not automatically dictate the owning side; in the examples below, the child owns the FK even though the parent may be persisted first and cascade to the child.

Other concepts to separate:

| Configuration | What it determines |
|---|---|
| `cascade` | Propagates `persist`, `merge`, `remove`, etc. between entities |
| `orphanRemoval` | Deletes the child when it is removed from the association under ORM semantics |
| `fetch` | Whether Hibernate loads the association immediately or attempts to defer it |
| `optional` | Whether the association on the declaring side may be absent |
| `nullable` | Metadata about whether the FK column allows NULL |
| `unique` | Metadata requiring column/schema uniqueness |

They are related but cannot substitute for one another. In particular, `cascade = ALL` does not create `UNIQUE` in the database, and `optional = false` does not automatically guarantee the parent → child direction always has a child row.

## 3. First approach: one-to-one via unique foreign key

Consider the `UserAccount` and `UserProfile` entities. The profile has an independent ID; each profile points to exactly one account, and each account has at most one profile.

### 3.1. Target DDL

```sql
-- Illustrative SQL; identity syntax depends on the DBMS.
create table user_accounts (
    id bigint generated by default as identity primary key,
    username varchar(80) not null unique
);

create table user_profiles (
    id bigint generated by default as identity primary key,
    display_name varchar(150) not null,
    avatar_url varchar(500),
    user_id bigint not null,

    constraint fk_user_profiles_user
        foreign key (user_id) references user_accounts(id),
    constraint uk_user_profiles_user unique (user_id)
);
```

The `user_profiles` table has **two identifier columns with different roles**: `id` identifies the profile, while `user_id` identifies the account the profile belongs to. The ID values do not need to match: profile ID 500 can belong to account ID 10.

This is a relationship where **each profile has exactly one account**, while **each account has 0 or 1 profile**. A user without a profile is still valid because the database does not force every row in `user_accounts` to be referenced by `user_profiles`.

### 3.2. Java entity for the account side

```java
import jakarta.persistence.*;

@Entity
@Table(name = "user_accounts")
public class UserAccount {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 80, unique = true)
    private String username;

    protected UserAccount() {}

    public UserAccount(String username) {
        this.username = username;
    }

    public Long getId() { return id; }
    public String getUsername() { return username; }
}
```

### 3.3. Java entity for the profile side: owning side

```java
import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(name = "user_profiles")
public class UserProfile {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    @Column(name = "avatar_url", length = 500)
    private String avatarUrl;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "user_id",
        nullable = false,
        unique = true,
        foreignKey = @ForeignKey(name = "fk_user_profiles_user")
    )
    private UserAccount user;

    protected UserProfile() {}

    public UserProfile(UserAccount user, String displayName) {
        this.user = Objects.requireNonNull(user);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public Long getId() { return id; }
    public UserAccount getUser() { return user; }
    public String getDisplayName() { return displayName; }

    void assignUser(UserAccount user) {
        this.user = user;
    }
}
```

Key meaning:

```java
@OneToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "user_id", nullable = false, unique = true)
private UserAccount user;
```

- `@OneToOne` tells the ORM that `UserProfile.user` is a one-to-one association.
- `@JoinColumn(name = "user_id")` specifies the FK column in the `user_profiles` table.
- `unique = true` directs Hibernate to create uniqueness when generating the schema.
- `nullable = false` directs a `NOT NULL` column; `optional = false` describes a required association.
- `fetch = LAZY` requests deferred loading when the provider can fulfill it.

Java code having uniqueness metadata **does not prove production has the constraint**. If the schema is managed with Flyway/Liquibase, a migration must create the corresponding unique/FK constraints. Even when Hibernate generates DDL, the actual SQL depends on the dialect and schema management configuration.

### 3.4. Persisting both entities

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        UserAccount account = new UserAccount("alice");
        session.persist(account);

        UserProfile profile =
            new UserProfile(account, "Alice Nguyen");
        session.persist(profile);

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Since no cascade is declared yet, the example persists each entity individually. Upon flush/commit, Hibernate manages writing the account and profile according to the mapping, identifier generation, and FK. With `GenerationType.IDENTITY`, the INSERT to obtain the ID may occur earlier than the end-of-transaction flush.

At runtime, creating `new UserProfile(account, ...)` only creates a Java object. It does not immediately insert a row; `persist` or an appropriate persistence propagation operation is required.

### 3.5. Looking up the account from the profile

```java
UserProfile profile = session.find(UserProfile.class, 500L);
String username = profile.getUser().getUsername();
```

When reading the profile row, Hibernate knows `user_id` and can create a reference/proxy to defer loading the account. However, the actual number of SQL queries depends on `fetch`, persistence context state, caching, and other fetch requests. You should not claim every call above produces exactly one SQL statement.

## 4. Bidirectional relationship and how to use `mappedBy`

In the example above, the code only navigates from `UserProfile` to `UserAccount`. If business logic needs `account.getProfile()`, add the inverse side in `UserAccount`:

```java
// Add to UserAccount:
@OneToOne(
    mappedBy = "user",
    fetch = FetchType.LAZY,
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private UserProfile profile;

public UserProfile getProfile() {
    return profile;
}

public void attachProfile(UserProfile newProfile) {
    if (this.profile != null) {
        throw new IllegalStateException("Account already has a profile");
    }
    this.profile = java.util.Objects.requireNonNull(newProfile);
    newProfile.assignUser(this);
}
```

`mappedBy = "user"` points to the **`UserProfile.user`** field, not the SQL column `user_id`. Hibernate knows that the inverse and owning fields describe the same relationship.

Do not add `@JoinColumn(name = "user_id")` on both sides if you are trying to map **a single FK column on `UserProfile`**. When both sides are configured as owners, the ORM schema may end up with two relationships or unexpected join columns.

### Synchronizing both sides in the object graph

This is why the `attachProfile` helper is needed:

```java
UserAccount account = new UserAccount("alice");
UserProfile profile = new UserProfile(account, "Alice Nguyen");

account.attachProfile(profile);
session.persist(account); // CascadeType.ALL includes PERSIST.
```

When updating a bidirectional relationship, always keep `account.profile` and `profile.user` consistent. Hibernate uses the owning side as the source for FK updates; changing only the inverse side is not a reliable way to persist the relationship.

`CascadeType.ALL` on the parent is appropriate if the profile truly depends on the account. Do not casually place `CascadeType.REMOVE` from `UserProfile.user` to `UserAccount`: deleting a profile and also deleting the account is usually against business intent.

## 5. `orphanRemoval` and replacing a profile

With the relationship:

```java
@OneToOne(
    mappedBy = "user",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private UserProfile profile;
```

`orphanRemoval = true` indicates that a profile detached from an account will be deleted according to ORM lifecycle semantics. A helper can be written as:

```java
// In UserAccount:
public void removeProfile() {
    UserProfile old = this.profile;
    if (old == null) {
        return;
    }

    this.profile = null;
    old.assignUser(null);
}
```

Note that the profile's `user_id` is `NOT NULL`. When orphan removal operates, the goal is to **DELETE the profile row**, not keep a profile with `user_id NULL`. The intermediate state in the object graph only serves lifecycle management before flush.

`orphanRemoval` differs from cascade REMOVE:

| Mechanism | When is it meaningful? |
|---|---|
| `CascadeType.REMOVE` | Deletes the parent and propagates deletion to the child according to the mapping |
| `orphanRemoval = true` | The child is removed from the association and considered due for deletion |
| `ON DELETE CASCADE` on FK | The database automatically deletes the child when the parent is deleted per constraint, without invoking Java callbacks |

One or more mechanisms may be needed depending on the business rules; they are not equivalent and do not always behave the same way with cache updates, lifecycle callbacks, or managed entity state.

### Why might replacing an old profile with a new one fail?

Suppose account 10 already has profile A. The service detaches A and then attaches profile B within the same transaction. If the SQL inserts B with `user_id = 10` **before deleting A**, the database hits a `UNIQUE(user_id)` violation.

The order of INSERT/UPDATE/DELETE during flush depends on Hibernate and its action queue, so do not assume orphan removal automatically makes every replacement succeed. A few options:

- If from a business standpoint it is still the same profile, **update the existing profile A entity**.
- If it truly must be a new entity, explicitly design the delete, flush, and create sequence; keep in mind full transaction rollback if the operation fails.
- If the business keeps a history of multiple profiles over time, consider whether the current relationship is truly a permanent one-to-one or needs a history/active-record model instead.

## 6. What a unique FK protects and what it does not protect

A `NOT NULL UNIQUE` FK from profile to account guarantees:

- Every profile has a valid account (if the FK constraint is enforced).
- No two profiles point to the same account.
- No profile has a `NULL` `user_id`.
- An account **can still have no profile**.

Therefore, a one-to-one relationship is typically **0..1** in the parent → child direction, even when child → parent is 1.

An annotation on the inverse side:

```java
@OneToOne(mappedBy = "user", optional = false)
private UserProfile profile;
```

does not automatically create a database constraint requiring every account to have a child row. To guarantee **exactly one**, additional design is needed: creating both in one transaction, enforcing business rules, and/or using appropriate database mechanisms. A unidirectional FK cannot enforce existence from parent to child on its own.

If the FK is allowed to be NULL and only `UNIQUE` is set, many DBMSs permit multiple rows with NULL in a unique column; specifics vary by DBMS. In that case, profiles belonging to no account can coexist. If the domain forbids this, `NOT NULL` must be explicit.

## 7. Second approach: one-to-one with a shared primary key

Now consider `Customer` and `CustomerSettings`. Settings only exist within the scope of a single customer, do not need an independent ID, and make no sense transferred to another customer.

Desired schema:

```sql
create table customers (
    id bigint generated by default as identity primary key,
    full_name varchar(150) not null
);

create table customer_settings (
    customer_id bigint primary key,
    email_enabled boolean not null,
    theme varchar(20) not null,

    constraint fk_customer_settings_customer
        foreign key (customer_id) references customers(id)
);
```

`customer_settings.customer_id` is both the **PRIMARY KEY** and the **FOREIGN KEY**. It is unique because it is the PK, so a separate `UNIQUE(customer_id)` is unnecessary. There is no independent `settings.id`.

```text
customers:
  id = 42
  full_name = "An"

customer_settings:
  customer_id = 42   ← PK and FK
  email_enabled = true
  theme = "DARK"
```

The same value 42 identifies the customer in the main table and the settings in the child table. Yet they are still **two distinct entities**; sharing the same numeric ID does not mean they are the same Java object.

### 7.1. The `Customer` entity

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    protected Customer() {}

    public Customer(String fullName) {
        this.fullName = fullName;
    }

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
}
```

### 7.2. The `CustomerSettings` entity with `@MapsId`

```java
import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(name = "customer_settings")
public class CustomerSettings {
    @Id
    @Column(name = "customer_id")
    private Long customerId;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_id",
        nullable = false,
        foreignKey = @ForeignKey(
            name = "fk_customer_settings_customer"
        )
    )
    private Customer customer;

    @Column(name = "email_enabled", nullable = false)
    private boolean emailEnabled;

    @Column(name = "theme", nullable = false, length = 20)
    private String theme;

    protected CustomerSettings() {}

    public CustomerSettings(
        Customer customer, boolean emailEnabled, String theme
    ) {
        this.customer = Objects.requireNonNull(customer);
        this.emailEnabled = emailEnabled;
        this.theme = Objects.requireNonNull(theme);
    }

    public Long getCustomerId() { return customerId; }
    public Customer getCustomer() { return customer; }
    public boolean isEmailEnabled() { return emailEnabled; }
    public String getTheme() { return theme; }

    public void changeTheme(String newTheme) {
        this.theme = Objects.requireNonNull(newTheme);
    }
}
```

The core part:

```java
@Id
@Column(name = "customer_id")
private Long customerId;

@MapsId
@OneToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id")
private Customer customer;
```

**`@MapsId` tells Hibernate that the child's ID is derived from the ID of the parent association.** The child does not need `@GeneratedValue`, because the child's identifier comes from `customer.id`.

If you place `@GeneratedValue` on `CustomerSettings.customerId`, you are asking the child to generate an independent ID, contradicting the purpose of sharing a key.

### 7.3. Persisting with `@MapsId`

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        Customer customer = new Customer("Nguyen An");
        session.persist(customer);

        CustomerSettings settings =
            new CustomerSettings(customer, true, "DARK");
        session.persist(settings);

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

In terms of SQL, Hibernate may execute something roughly equivalent to:

```sql
insert into customers (full_name)
values ('Nguyen An');

-- Suppose the DB returns id = 42.
insert into customer_settings
    (customer_id, email_enabled, theme)
values (42, true, 'DARK');
```

The SQL example is purely explanatory. Actual ID generation, key retrieval, and column order depend on the dialect, identifier strategy, and Hibernate version.

When the child is persisted, Hibernate uses the `customer` association to determine the derived identifier. Do not manually set `settings.customerId = 42` without a corresponding `Customer` just to "make the data match".

### 7.4. Querying the child using the parent's ID directly

```java
CustomerSettings settings =
    session.find(CustomerSettings.class, customerId);
```

This is a key advantage of a shared PK: **the child's ID is also the parent's ID**. If you do not need to navigate `customer.getSettings()`, this query approach alone suffices for many services without requiring a bidirectional mapping.

```java
Customer customer = settings.getCustomer();
```

For a valid settings entity, `settings.getCustomerId()` and `customer.getId()` must refer to the same identifier.

## 8. Bidirectional shared primary key

If you need to call `customer.getSettings()`, add the inverse association in `Customer`:

```java
// In Customer:
@OneToOne(
    mappedBy = "customer",
    fetch = FetchType.LAZY,
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private CustomerSettings settings;

public CustomerSettings getSettings() {
    return settings;
}

public void installSettings(boolean emails, String theme) {
    if (this.settings != null) {
        throw new IllegalStateException("Settings already exist");
    }
    this.settings = new CustomerSettings(this, emails, theme);
}
```

`mappedBy = "customer"` points directly to the `CustomerSettings.customer` field, which is the owning side. When persisting the parent with cascade:

```java
Customer customer = new Customer("Nguyen An");
customer.installSettings(true, "DARK");
session.persist(customer);
```

Hibernate can cascade-persist the child and use `@MapsId` to synchronize the ID. If `CustomerSettings.customer` is not set, `@MapsId` has no association from which to derive the identifier.

Detaching settings from a customer with `orphanRemoval = true` can cause the settings row to be DELETED upon flush. If you only want to change the theme, update the existing managed entity instead of creating a new settings instance with the same primary key.

### A shared PK can still be an optional relationship

Even though `CustomerSettings.customer` is required, a `Customer` row does not necessarily have a `CustomerSettings` row. The DB allows:

```text
customers(id = 42) exists
customer_settings(customer_id = 42) does not exist
```

This is still a one-to-one relationship where the parent has 0..1 child. A shared PK/FK does not automatically turn the association into exactly-one from both sides.

## 9. `@MapsId` vs. `@PrimaryKeyJoinColumn`

In older Hibernate examples, you may encounter `@PrimaryKeyJoinColumn` used to map a join across primary key columns.

| Annotation | Meaning |
|---|---|
| `@MapsId` | Indicates that all or part of the entity's identifier is derived from the identifier of an association |
| `@PrimaryKeyJoinColumn` | Describes a join column involving a primary key, but does not by itself replace the full derived-identifier mechanism of `@MapsId` |

For the requirement "the child uses the parent's ID directly," `@MapsId` is generally the clearest expression and requires the least manual ID management in modern Hibernate/JPA.

With composite primary keys (`@EmbeddedId`), `@MapsId("attributeName")` can also map a portion of the identifier derived from an association. That scenario is more complex because you must define the embedded key, its columns, and the identifier class's equality. For a single-column shared PK as in this example, `@MapsId` without arguments is sufficient.

## 10. Direct comparison of the two strategies

| Aspect | Unique foreign key | Shared primary key |
|---|---|---|
| Does the child table have its own ID? | Yes | No, ID is taken from parent |
| FK column | Separate column, e.g. `user_id` | The PK column itself, e.g. `customer_id` |
| Uniqueness constraint | `UNIQUE(fk)` | `PRIMARY KEY(fk)` |
| Primary mapping | `@OneToOne` + `@JoinColumn(unique=true)` | `@Id` + `@MapsId` + `@OneToOne` |
| Can child ID differ from parent ID? | Yes | No |
| Use parent ID directly to `find(child)`? | Not guaranteed | Yes |
| Move child to another parent? | Structurally possible, depending on business rules | Unsuitable because it would change the PK |
| Lifecycle cascade | Decided independently | Often natural if child depends on parent |
| Can parent lack a child? | Yes | Yes |
| Best suited when | Child needs separate identity | Child is an extension sharing the same identity |

Neither strategy is universally faster. A shared PK saves a separate ID column, while a unique FK is advantageous if the child needs an independent lifecycle or identity. You must evaluate the domain, workload, indexes, caching, and schema policies.

## 11. The default fetch of `@OneToOne` is EAGER

In Jakarta Persistence, `@OneToOne` defaults to `fetch = FetchType.EAGER`. That means declaring:

```java
@OneToOne
private UserProfile profile;
```

does not mean Hibernate will wait until the getter is called to load the profile.

Many applications explicitly set:

```java
@OneToOne(fetch = FetchType.LAZY)
private UserProfile profile;
```

but **lazy one-to-one has special limitations**, especially on the inverse side.

### 11.1. The owning side already has the FK

When Hibernate loads `UserProfile`, the database row has `user_id`. It knows the association points to `UserAccount#10`, so in many mappings it can hold a proxy/reference and only run the user SELECT when actually needed.

### 11.2. The inverse side may have to check existence

When Hibernate loads `UserAccount#10`, the account row **has no column containing the profile ID**. Hibernate cannot tell from the parent row alone whether a profile exists or not. With a bidirectional `@OneToOne(mappedBy = "user")`, determining whether the value is null or a child can trigger an extra SELECT, depending on the Hibernate version, optionality, and bytecode enhancement setup.

A shared PK lets Hibernate know **the identifier if the child exists** (child ID equals parent ID), but it does not prove that the child row exists. Therefore, do not expect `fetch = LAZY` to automatically eliminate extra SELECTs on the inverse side in every case.

### 11.3. Bytecode enhancement and Hibernate versions

Hibernate supports bytecode enhancement for certain lazy attribute behaviors and entity management features. Older examples may use special annotations/instructions to lazy-load inverse one-to-one associations. These capabilities change across versions and configurations; measure the SQL on the actual Hibernate version you are using instead of assuming one explanation applies to every release.

## 12. N+1 can happen even with one-to-one

Suppose an API lists 100 accounts:

```java
List<UserAccount> accounts =
    session.createSelectionQuery(
        "from UserAccount a order by a.id",
        UserAccount.class
    ).getResultList();

for (UserAccount a : accounts) {
    UserProfile p = a.getProfile();
    if (p != null) {
        System.out.println(p.getDisplayName());
    }
}
```

If each inverse profile lookup issues a separate SQL query, the application can execute 1 query for accounts plus many profile queries. In some configurations, those extra queries happen early so the ORM can determine whether the association exists.

### Proactively fetching as needed

```java
List<UserAccount> accounts =
    session.createSelectionQuery("""
        select a
        from UserAccount a
        left join fetch a.profile
        order by a.id
        """, UserAccount.class)
    .getResultList();
```

`left join fetch` retains accounts without a profile. Using an inner `join fetch` would normally exclude accounts that have no profile.

Illustrative SQL:

```sql
select a.id, a.username,
       p.id, p.user_id, p.display_name, p.avatar_url
from user_accounts a
left join user_profiles p
  on p.user_id = a.id
order by a.id;
```

Because the FK is unique, each account joins at most one profile; there is no row multiplication like with a one-to-many collection. Still, the SELECT might read many unnecessary columns, so for simple views you can use a DTO projection.

```java
public record AccountCard(
    Long id, String username, String displayName
) {}
```

```java
List<AccountCard> cards = session.createSelectionQuery("""
    select new com.example.AccountCard(
        a.id, a.username, p.displayName
    )
    from UserAccount a
    left join a.profile p
    order by a.id
    """, AccountCard.class)
    .getResultList();
```

The record and package must actually exist in the project. DTOs avoid relying on lazy associations after the Session closes and reduce hydrated data when the UI only needs a few fields.

EntityGraph is another option when you want to configure fetching for a use case without repeating `join fetch` in HQL statements.

## 13. A shared PK does not merge two entities into one

`Customer#42` and `CustomerSettings#42` share the same ID value, yet Hibernate still manages them as two separate entity identities:

```text
(Customer, 42)
(CustomerSettings, 42)
```

Both have their own state, lifecycle callbacks, dirty checking, and version management.

If `@Version` is placed on both parent and child, modifying settings does not automatically guarantee incrementing the parent's version in all mappings. You must design transactions, optimistic locking, and related invariants if business rules require coordinating changes to both.

If the supplementary data is really just a group of columns belonging to **the same logical entity**, `@SecondaryTable` can be an alternative:

```java
@Entity
@Table(name = "customers")
@SecondaryTable(
    name = "customer_details",
    pkJoinColumns = @PrimaryKeyJoinColumn(name = "customer_id")
)
public class Customer {
    @Id
    private Long id;

    @Column(table = "customer_details")
    private String biography;
}
```

Here there is still only **one `Customer` entity** spanning multiple tables, unlike `Customer` and `CustomerSettings`, which are two entities linked via `@OneToOne + @MapsId`. Do not choose two entities merely because the schema currently has two tables if the extra data truly lacks an independent lifecycle.

## 14. Deleting the parent and handling the foreign key

Suppose an account has a profile. If the database only has a standard FK, deleting the account before deleting the profile can fail because the child row still references the parent.

The ORM can handle this via an appropriate cascade remove:

```java
@OneToOne(
    mappedBy = "user",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private UserProfile profile;
```

However, cascade is an **ORM object lifecycle rule**. If a SQL script directly deletes the parent, Java cascade does not run. To have the database automatically delete the child on SQL operations, the FK must have an appropriate `ON DELETE CASCADE`. That is a different mechanism from `CascadeType.REMOVE` and has different effects on lifecycle callbacks and caches.

Do not cascade REMOVE from child to parent if the profile is merely a secondary component; deleting a profile and deleting the account is usually a serious business bug.

With a shared PK, deleting the child does not mean deleting the parent. Deleting a parent that has a child is still subject to the FK constraint just like a unique FK and requires an appropriate cascade/deletion strategy.

## 15. When does a shared PK become inconvenient?

Suppose there is a requirement to transfer a profile from user 10 to user 20.

**Unique FK:**

```text
profile.id = 500
profile.user_id = 10

becomes
profile.id = 500
profile.user_id = 20
```

Structurally, the FK can be updated if account 20 has no profile yet and the domain permits it. The profile still keeps ID 500.

**Shared PK:**

```text
settings.customer_id = 10 (PK + FK)
```

To attach the settings to customer 20, the primary key would have to change from 10 to 20. **A managed entity's identifier must not be treated like a regular field that can be changed arbitrarily.** This may require deleting the old entity and creating a new one, with risks to identity and integrity.

Therefore, if a child might change parents, or external systems reference the child's ID, a unique FK with its own ID is usually more flexible.

Additionally, within a persistence context, creating two different child instances with the same shared ID can cause entity identity conflicts. When only changing the theme or a few attributes, updating the existing managed child is more appropriate:

```java
CustomerSettings settings =
    session.find(CustomerSettings.class, 42L);

if (settings != null) {
    settings.changeTheme("LIGHT");
}
```

## 16. Concurrency: a unique constraint cannot be replaced by a pre-check alone

Suppose two concurrent requests try to create a profile for account 10:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: SELECT profile WHERE user_id=10
    DB-->>A: Not found
    B->>DB: SELECT profile WHERE user_id=10
    DB-->>B: Not found
    A->>DB: INSERT profile(user_id=10)
    B->>DB: INSERT profile(user_id=10)
    DB-->>A: One transaction can commit
    DB-->>B: One transaction can hit a UNIQUE violation
```

Querying "does it already exist?" in the service only helps return an early message; it does not eliminate the race condition. The schema must have `UNIQUE(user_id)` or `PRIMARY KEY(user_id)` by design. Without a real constraint, two transactions can write data that violates the model.

The error may occur when JDBC executes the INSERT, at flush, or at commit depending on the DBMS and constraint. After a write failure, roll back and end the failed unit of work; do not continue using the Session as if the persistence context were still consistent.

If optimistic locking `@Version` is used on the account, it can help detect concurrent updates **on the same account row**, but it does not replace uniqueness across two independent profiles.

## 17. Debugging mapping and performance issues

To diagnose a one-to-one mapping, examine the **entity mapping**, the **actual DDL**, and the **SQL Hibernate executed**.

### 17.1. Enabling SQL logging when needed

With Hibernate ORM 6+ in Spring Boot:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Do not leave bind TRACE enabled long-term in production because sensitive data may appear in logs. Older Hibernate versions may use a different bind logger name.

### 17.2. Checking the database schema

With a unique FK, verify:

```text
user_profiles.id       : PRIMARY KEY
user_profiles.user_id  : FOREIGN KEY users(id)
user_profiles.user_id  : UNIQUE
user_profiles.user_id  : NOT NULL (if profile requires a user)
```

With a shared PK:

```text
customer_settings.customer_id : PRIMARY KEY
customer_settings.customer_id : FOREIGN KEY customers(id)
```

Do not rely on `@JoinColumn(unique = true)` to conclude production has the constraint. If schema generation is disabled, the annotation is only Hibernate metadata. An unapplied migration or schema drift can break cardinality. `hbm2ddl.auto=validate` is also not a comprehensive audit of every unique/FK constraint across all dialects.

### 17.3. Common error table

| Symptom | Possible explanation | What to check |
|---|---|---|
| One user has two profiles in DB | Missing real unique FK | DDL and migrations |
| Adding profile reports unique constraint | User already has a profile or race condition | `user_id` value, transactions |
| `PropertyValueException` on flush | Owning side null despite required association | Helper assigning `child.user`, nullability |
| `TransientPropertyValueException` | Child references an unpersisted transient parent | Persist order/cascade |
| `@MapsId` does not generate child ID as expected | Parent not assigned or wrong ID mapping | `@Id`, `@MapsId`, `@JoinColumn` |
| `LazyInitializationException` | Accessing association after Session closed | Fetch plan and transaction boundary |
| Multiple SELECTs when listing accounts | Inverse one-to-one/fetch unsuitable | SQL log, DTO, join fetch |
| Deleting account fails with FK violation | Child still references it | Cascade/child deletion/ON DELETE |
| Replacing child hits unique/PK error | Old child not yet deleted or duplicate identity | Replace and flush workflow |
| SQL join produces more rows than expected | Schema already violated uniqueness or wrong join | Constraints and actual data |

Hibernate/drivers/frameworks may wrap DB errors in various exceptions. Inspect the root cause, SQLSTATE, and constraint name instead of merely matching message text.

## 18. Choosing a design by scenario

**Scenario A: the profile has an independent identity.**

Requirements include an API `/profiles/{profileId}`, independent history tracking, or moving profiles between accounts. Choose **unique FK**:

```text
user_accounts(id PK)
user_profiles(id PK, user_id FK UNIQUE NOT NULL)
```

**Scenario B: settings depend completely on the customer.**

No reason to issue a separate ID, no moving settings to another customer; only needs loading by customer ID. Choose **shared PK**:

```text
customers(id PK)
customer_settings(customer_id PK + FK)
```

**Scenario C: supplementary info is just columns of the same entity.**

No separate entity lifecycle is needed, yet the schema splits out some columns. Consider `@SecondaryTable` instead of creating a new entity with `@OneToOne`.

**Scenario D: each account has multiple historical profile versions.**

If an account is allowed to have old profiles and a new profile, the relationship across all profiles **is no longer one-to-one**. You can model a one-to-many for history plus a reference to the current profile, or a conditional unique constraint on active records depending on the DBMS. Do not force `@OneToOne` onto what is actually a one-to-many relationship over time.

## 19. Workflow for designing a one-to-one relationship

1. **Determine cardinality:** does each parent have 0..1 or strictly 1 child? Must the child belong to a parent?
2. **Determine identity:** does the child need a separate ID or reuse the parent's ID?
3. **Design DDL:** unique FK or shared PK/FK; add proper nullability and FK constraints.
4. **Designate the owning side:** where `@JoinColumn` is declared; if bidirectional, the inverse uses `mappedBy` with the exact Java field name.
5. **Design helpers:** keep both Java references synchronized when attaching/detaching the relationship.
6. **Choose cascade and orphan removal:** match business lifecycle rules and avoid unintended upward deletion of the parent.
7. **Choose fetch strategy:** look at actual queries and which fields the UI needs; do not assume inverse LAZY will avoid extra SQL.
8. **Set transaction boundaries:** persist/update/delete under appropriate transactions; handle uniqueness races.
9. **Verify production schema and SQL:** Hibernate metadata does not replace migrations.

```mermaid
flowchart TD
    A["Are two independent entities needed?"] -->|No| ST["One entity or @SecondaryTable"]
    A -->|Yes| B{"Does child need a separate ID?"}
    B -->|Yes| FK["Unique foreign key\n@OneToOne + @JoinColumn(unique=true)"]
    B -->|No| SPK["Shared primary key\n@Id + @MapsId + @OneToOne"]
    FK --> M["Define owner / mappedBy"]
    SPK --> M
    M --> C["Cascade, orphanRemoval, fetch"]
    C --> D["Migrations, DB constraints, and actual SQL"]
```

## 20. Typical misconceptions

| Statement | Correct understanding |
|---|---|
| "Declaring `@OneToOne` means the database cannot have two children." | A real unique FK or shared primary key is needed in the DB. |
| "`mappedBy` is the SQL column name." | It is the Java property name on the owning side. |
| "The owning side is whichever side calls `persist()` first." | The owning side is the side mapping the FK; persist order does not decide it. |
| "`optional=false` on the parent ensures every parent has a child." | A unidirectional FK does not enforce existence in the reverse direction. |
| "`nullable=false` and `unique=true` are the same." | They enforce two different things. |
| "A shared PK also needs `@GeneratedValue` on the child." | The child obtains its ID via `@MapsId` from the parent. |
| "Same ID means the same Java entity." | Identity also includes entity type; the two classes remain distinct. |
| "`CascadeType.ALL` should be put on both sides." | Cascade must follow lifecycle rules; deleting upward from child to parent is very dangerous. |
| "`fetch=LAZY` guarantees no extra SELECT." | An inverse one-to-one may need a query to determine whether a child exists. |
| "`orphanRemoval` always replaces a child safely in one flush." | SQL execution order can hit UNIQUE or PK conflicts. |
| "You can change the parent of a shared-PK child with a setter." | Changing the parent alters the child's identifier, not a normal FK update. |
| "`@SecondaryTable` is just another way to write two one-to-one entities." | `@SecondaryTable` still represents a single entity spanning multiple tables. |

## 21. Remember with two mapping snippets

**Unique foreign key:**

```java
@Entity
class UserProfile {
    @Id @GeneratedValue
    Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "user_id", nullable = false, unique = true)
    UserAccount user;
}
```

```text
user_profiles.id       = profile's own PK
user_profiles.user_id  = FK to users.id
user_profiles.user_id  = UNIQUE
```

**Shared primary key:**

```java
@Entity
class CustomerSettings {
    @Id
    Long customerId;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id")
    Customer customer;
}
```

```text
customer_settings.customer_id = settings' PK
customer_settings.customer_id = FK to customers.id
```

Concise decision rule:

- If the child **needs an independent identity**, use a unique FK.
- If the child **is identified completely by the parent**, use a shared PK with `@MapsId`.
- If the relationship is **bidirectional**, one side is the owning side and the other uses `mappedBy`.
- If the child **depends in lifecycle** on the parent, consider cascade/orphanRemoval in the right direction.
- If optimizing reads, observe lazy behavior and use join fetch or DTOs where appropriate.
- In all cases, check the **actual DDL and database constraints** to ensure the Hibernate mapping and stored data reflect the same one-to-one relationship.

A reliable design begins with a business question: **"Does the supplementary data have its own identity, or is it an extension of the parent?"** Answering that leads directly to either a unique foreign key or a shared primary key, after which you finalize the corresponding annotations, transactions, and fetch strategy.
