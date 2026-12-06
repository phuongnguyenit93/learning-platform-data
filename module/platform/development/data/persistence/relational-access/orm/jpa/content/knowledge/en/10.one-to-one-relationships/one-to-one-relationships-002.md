# Choosing the Owning Side for Bidirectional Relationships

In JPA, a one-to-one relationship (`@OneToOne`) represents an entity associating with at most one other entity on the opposite side. For example, an `Account` can have one `AccountProfile`, and an `AccountProfile` belongs to exactly one `Account`. When the Java model needs navigation from **both sides**, we use a **bidirectional association**.

The most important point is not simply writing two `@OneToOne` annotations. JPA requires designating **one owning side** and **one inverse (non-owning) side**. The owning side determines the relationship mapping in the database; the inverse side references back to the property on the owning side using `mappedBy`. If chosen poorly or configured inconsistently across both sides, the application may create redundant foreign keys, read incorrect data, throw errors on save, or appear to have updated the relationship while the database remains unchanged.

This lesson moves from table design to entity code, then compares approaches for choosing the owning side, explains how to synchronize the object graph, cascades, transactions, lazy loading, and the shared primary key case (`@MapsId`).

## 1. Properly Understanding the "Owning Side" in JPA

Consider two Java objects:

```java
account.getProfile();
profile.getAccount();
```

Both calls express **a single business relationship**. In the database, the relationship can be stored using a single foreign key column, such as `account_profiles.account_id` pointing to `accounts.id`. Therefore, JPA needs to know which mapping is the authoritative source defining the relationship so it can create and update the foreign key column.

The **owning side** is the side JPA uses to manage the relationship mapping. For a one-to-one relationship using a direct foreign key, this is usually the entity whose table **contains the foreign key column**. The owning side has `@JoinColumn` or declares `@JoinTable`, while the **inverse side** has `@OneToOne(mappedBy = "...")`.

| Concept | Meaning | Mapping Indicator |
|---|---|---|
| **Owning side** | The side defining the physical mapping used to store the link | `@OneToOne` with `@JoinColumn`/`@JoinTable`, no `mappedBy` |
| **Inverse side** | The side navigating back across the same relationship | `@OneToOne(mappedBy = "propertyName")` |
| **Foreign key** | Database column referencing a row in another table | E.g., `account_profiles.account_id` |
| **Uniqueness constraint** | Constraint ensuring each parent row is referenced at most once | `UNIQUE(account_id)` or that column being the PK |
| **Logical owner/aggregate root** | Business object managing the lifecycle or behavior of another object | Does not necessarily coincide with JPA's owning side |

Keep in mind: **"ownership" in `@OneToOne` is an ORM mapping concept**, not object ownership in the Java sense, not who has permission to edit data, and not necessarily the aggregate root in Domain-Driven Design (DDD).

For example, `Account` may be the aggregate root responsible for creating/deleting `AccountProfile`, while the JPA owning side is `AccountProfile.account` because the foreign key resides on the `account_profiles` table.

### One Relationship, Two Navigation Directions

```mermaid
flowchart LR
    A["Account entity"]
    B["AccountProfile entity"]
    C[("accounts\nid PK")]
    D[("account_profiles\nid PK\naccount_id FK UNIQUE")]
    A -->|"profile; inverse: mappedBy=account"| B
    B -->|"account; owning: JoinColumn"| A
    C -. "1 : 0..1" .- D
    D -->|"account_id references id"| C
```

The diagram shows two access directions in Java, but only a single `account_id` column in the database stores the relationship. `mappedBy` is the piece of information telling the provider that both Java directions point to the **same** association.

## 2. Before Writing Annotations: Determine Which Table Holds the Foreign Key

For a one-to-one relationship between `accounts` and `account_profiles`, there are two common direct foreign key options.

### Option A: Foreign Key Resides in the Profile Table

```sql
CREATE TABLE accounts (
    id       BIGINT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE account_profiles (
    id            BIGINT PRIMARY KEY,
    account_id    BIGINT NOT NULL UNIQUE,
    display_name  VARCHAR(200),
    CONSTRAINT fk_profile_account
        FOREIGN KEY (account_id) REFERENCES accounts(id)
);
```

Characteristics:

- Every profile must have an account because `account_id NOT NULL`.
- An account has **at most one profile** because of `UNIQUE(account_id)`.
- An account **may not have a profile yet**; the database does not require a profile row to exist for every account.
- The JPA owning side is typically `AccountProfile.account`.
- `Account.profile` is the inverse side.

This is a natural choice when profile is **supplementary data dependent on account** and is created after the account.

### Option B: Foreign Key Resides in the Account Table

```sql
CREATE TABLE account_profiles (
    id           BIGINT PRIMARY KEY,
    display_name VARCHAR(200)
);

CREATE TABLE accounts (
    id         BIGINT PRIMARY KEY,
    username   VARCHAR(100) NOT NULL UNIQUE,
    profile_id BIGINT UNIQUE,
    CONSTRAINT fk_account_profile
        FOREIGN KEY (profile_id) REFERENCES account_profiles(id)
);
```

Characteristics:

- An account may have no profile because `profile_id` allows `NULL`.
- Two accounts cannot reference the same profile due to `UNIQUE(profile_id)` for non-`NULL` values.
- The JPA owning side is `Account.profile`.
- `AccountProfile.account` is the inverse side.

This model is suitable when the foreign key on the account side reflects an existing schema or business semantics. However, if the profile is created as an extension of the account and always requires an account to exist, placing the FK on the profile is usually more convenient.

### You Cannot Choose the Owning Side by Class Name Alone

There is no universal rule that a class called "parent", "owner", or "created first" must always be the owning side. Consider:

1. **Which table already has the foreign key column?** If the database exists, the mapping should faithfully reflect the schema.
2. **Which side can exist independently?** If a profile cannot exist without an account, placing the FK on profile expresses that dependency clearly.
3. **Which side is optional?** Whether the FK allows `NULL` or has a `NOT NULL` constraint must match requirements.
4. **Which entity is created first and what is its lifecycle?** Avoid creating circular dependencies that make inserting data or managing cascades difficult.
5. **Do you want a shared primary key?** This case typically picks the dependent entity as the owning side with `@MapsId`.
6. **Is there an existing join table?** Some schemas use `@JoinTable`; in that case, the owning side is declared on the side defining the join table.

## 3. Complete Example: `AccountProfile` as the Owning Side

We choose Option A: the `account_profiles` table contains `account_id`. An account has at most one profile, while a profile must link to an account.

### 3.1. The `Account` Entity: Inverse Side with `mappedBy`

```java
package example.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "accounts")
public class Account {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 100)
    private String username;

    @OneToOne(
        mappedBy = "account",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private AccountProfile profile;

    protected Account() {
    }

    public Account(String username) {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("Username is required");
        }
        this.username = username;
    }

    public Long getId() {
        return id;
    }

    public AccountProfile getProfile() {
        return profile;
    }

    public void attachProfile(AccountProfile newProfile) {
        if (newProfile == null) {
            throw new IllegalArgumentException("Profile is required");
        }
        if (this.profile != null) {
            throw new IllegalStateException("Account already has a profile");
        }
        if (newProfile.getAccount() != null) {
            throw new IllegalStateException("Profile already belongs to an account");
        }

        this.profile = newProfile;
        newProfile.attachTo(this);
    }

    public void removeProfile() {
        if (this.profile == null) {
            return;
        }
        AccountProfile old = this.profile;
        this.profile = null;
        old.detachFrom(this);
    }
}
```

The inverse side has key points:

- `mappedBy = "account"` points to the **`account` field name on `AccountProfile`**, not the `account_id` column.
- Do not put `@JoinColumn` on the `Account.profile` field in this bidirectional model.
- `cascade = CascadeType.ALL` and `orphanRemoval = true` represent a **lifecycle decision**: account manages persisting, merging, and removing the profile, and deletes the profile when detached from the relationship under orphan removal rules.
- Cascade and orphan removal can be declared on the inverse side when appropriate; they **do not turn the inverse side into the owning side**.

The `attachProfile` and `removeProfile` helpers enforce business invariants to prevent attaching a single profile to multiple accounts and to keep both Java references consistent.

### 3.2. The `AccountProfile` Entity: Owning Side with `@JoinColumn`

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "account_id",
        referencedColumnName = "id",
        nullable = false,
        unique = true
    )
    private Account account;

    @Column(name = "display_name", length = 200)
    private String displayName;

    protected AccountProfile() {
    }

    public AccountProfile(String displayName) {
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public Account getAccount() {
        return account;
    }

    void attachTo(Account newAccount) {
        if (newAccount == null) {
            throw new IllegalArgumentException("Account is required");
        }
        if (this.account != null) {
            throw new IllegalStateException("Profile already assigned");
        }
        this.account = newAccount;
    }

    void detachFrom(Account oldAccount) {
        if (this.account != oldAccount) {
            throw new IllegalStateException("Mismatched owning account");
        }
        this.account = null;
    }
}
```

**Reading the mapping from the database perspective:**

- `AccountProfile.account` is annotated with `@OneToOne` and **has no `mappedBy`**: this is the owning side.
- `@JoinColumn(name = "account_id")` places the foreign key column on the `account_profiles` table.
- `referencedColumnName = "id"` points to `accounts.id`. If referencing the primary key and there is no special naming requirement, this attribute can usually be omitted.
- `unique = true` expresses the one-to-one constraint on the FK column during schema generation. In production, ensure the database actually has a `UNIQUE` constraint.
- `optional = false` indicates that a profile must have an account, combined with `nullable = false` and `NOT NULL` in the schema.

In the example, the package-private `detachFrom` method may temporarily set `account = null` in the object graph when removing the profile from its parent. Because `orphanRemoval = true`, the provider will handle **deleting the dependent entity**, rather than using that null state to try saving a standalone profile violating `NOT NULL`. This helper is meant for the removal flow, not as an API to transfer a profile to another account while keeping the same row.

### 3.3. Why Not Put `mappedBy` on Both Sides?

Putting `mappedBy` on both sides leaves neither side responsible for the physical mapping. Conversely, if both sides declare their own `@JoinColumn` without using `mappedBy`, the provider may treat them as **two independent associations** and create two foreign keys.

Correct model:

```java
// Account — inverse
@OneToOne(mappedBy = "account")
private AccountProfile profile;

// AccountProfile — owning
@OneToOne
@JoinColumn(name = "account_id", unique = true)
private Account account;
```

Common incorrect model:

```java
// Account
@OneToOne
@JoinColumn(name = "profile_id")
private AccountProfile profile;

// AccountProfile
@OneToOne
@JoinColumn(name = "account_id")
private Account account;
```

This does not automatically become "one bidirectional relationship": JPA sees two independent owning mappings with two different FK columns. Data can become contradictory: `accounts.profile_id` pointing to one profile, while `account_profiles.account_id` points to a different account.

## 4. Which Property Does `mappedBy` Point To?

Suppose the owning side declares:

```java
@OneToOne
@JoinColumn(name = "owner_account_id")
private Account ownerAccount;
```

The inverse side must use:

```java
@OneToOne(mappedBy = "ownerAccount")
private AccountProfile profile;
```

**Do not use**:

```java
@OneToOne(mappedBy = "owner_account_id") // Wrong: this is the SQL column name.
private AccountProfile profile;
```

`mappedBy` always refers to the **Java relationship property name on the owning side**. If the owning side uses property access, the referenced name is the persistent property name; for instance, `getOwnerAccount()` corresponds to property `ownerAccount`.

### Quick Ways to Verify by Reasoning About the Mapping

| Question | How to Determine |
|---|---|
| Which property has `@JoinColumn`? | Usually the owning side for FK mapping |
| Which property has `mappedBy`? | The inverse side |
| What name is the value of `mappedBy`? | The relationship field/property name on the owning side |
| What if field `ownerAccount` is renamed? | Update `mappedBy = "ownerAccount"` on the inverse side |
| What if column `owner_account_id` is renamed? | Update `@JoinColumn(name = ...)`; `mappedBy` still points to the Java name |
| Does the database have two opposing FKs? | Review whether two independent relationships were mistakenly mapped |

JPA may detect an invalid `mappedBy` during metadata initialization or persistence unit startup; the exact error type and message depend on the provider.

## 5. Updating the Relationship: The Owning Side Determines What Gets Written

JPA manages the relationship in the database based on the owning side mapping. Therefore, **modifying only the inverse field** is not a reliable way to update the relationship.

Example:

```java
Account account = em.find(Account.class, accountId);
AccountProfile profile = new AccountProfile("Minh");

// Suppose the application only sets account.profile = profile.
// profile.account is still null.
```

When the provider prepares to `INSERT` the profile, the `account_id` value comes from `profile.account`. If the owning side has not been set, the FK column may be null and violate constraints, or the relationship may not be persisted as expected.

Set both directions together:

```java
Account account = em.find(Account.class, accountId);
AccountProfile profile = new AccountProfile("Minh");

account.attachProfile(profile); // Helper updates both sides.
// CascadeType.ALL from account.profile can persist profile when appropriate.
```

If you want more explicit code, you can call `em.persist(profile)` once the profile is attached to the association. However, there is no need to re-persist an already managed `account`, and cascade must not be assumed to exist automatically if the mapping does not declare it.

### Distinguishing the Object Graph from the Database Foreign Key

On the Java heap, the relationship is represented by **two references**:

```text
Account.profile --------> AccountProfile
Account <-------- AccountProfile.account
```

In the database, only one is needed:

```text
account_profiles.account_id ---> accounts.id
```

JPA **does not guarantee** that assigning the owning Java field will immediately update the inverse field in memory (or vice versa). The provider manages persistence, while keeping both sides of the object graph consistent in memory is the responsibility of application code.

### Why Helper Methods Are Worth Using

A helper groups sequential steps together:

1. Validate constraints and relationship cardinality.
2. Set the reference on the owning side.
3. Set the inverse reference.
4. If an old object exists, handle unlinking/deletion according to business rules.
5. Ensure external code cannot produce an inconsistent Java state.

A helper cannot replace a database unique constraint; you must still account for two concurrent transactions competing to assign a profile to the same account, where database constraints/locking will protect uniqueness.

## 6. Saving and Deleting Relationships in a Transaction

### 6.1. Creating an Account Together with Its Profile

With the two entities from Section 3, cascading from `Account.profile`:

```java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();

    Account account = new Account("minh");
    AccountProfile profile = new AccountProfile("Minh Nguyen");
    account.attachProfile(profile);

    em.persist(account);
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Because `cascade = CascadeType.ALL` is on `Account.profile`, persisting account can propagate to profile. The provider must obtain the account's ID to write the `account_profiles.account_id` column. With `GenerationType.IDENTITY`, the account `INSERT` may execute early to acquire the key; execution order and statement count depend on the provider.

Without cascade, you can do:

```java
em.persist(account);
em.persist(profile);
```

The critical requirement remains that **`profile.account` must point to the right account**. The `mappedBy` annotation does not make Hibernate/EclipseLink infer the link from an object graph that only updated the inverse side.

### 6.2. Deleting the Profile While Keeping the Account

If `Account.profile` has `orphanRemoval = true`:

```java
Account account = em.find(Account.class, accountId);
account.removeProfile();
// When synchronized within the transaction, the provider handles deleting the orphaned profile.
```

This is a business choice: profile depends completely on account. If profile is independent data or allowed to move to another account, `orphanRemoval = true` can cause unwanted deletions.

If **orphan removal is not enabled**, clearing one side of the relationship is not enough to delete the profile record. With `account_id NOT NULL`, to stop a profile from belonging to its old account, the application must choose: **delete the profile**, **move it to another account per business logic**, or **change the schema to allow a profile without an account**. You cannot expect JPA to successfully save a row whose mandatory `account_id` is null.

### 6.3. Deleting Both Account and Profile

`CascadeType.REMOVE` (included in `CascadeType.ALL`) can propagate removing the account to the profile:

```java
Account account = em.find(Account.class, accountId);
em.remove(account);
```

The JPA provider orders the necessary operations to respect foreign keys as far as possible. If the database also has `ON DELETE CASCADE`, that is a separate DB-level mechanism, not equivalent to JPA cascade configuration. When enabling both, understand how the provider executes deletes and manages persistence context state.

### 6.4. Replacing One Profile with Another

With a fully dependent one-to-one and a unique FK, replacing the old profile can cause two profile rows to temporarily reference the same account if the provider executes `INSERT` for the new profile before `DELETE` for the old profile. In that case, the database reports a `UNIQUE(account_id)` violation.

One deliberate way to handle this:

```java
em.getTransaction().begin();

Account account = em.find(Account.class, accountId);
account.removeProfile();
em.flush(); // Push the old profile deletion to the database within the transaction.

account.attachProfile(new AccountProfile("New profile"));
// Need to persist the new profile according to mapping/cascade and managed state.

em.getTransaction().commit();
```

Do not mistake `flush()` for commit: both deletion and creation can still be rolled back together. In some cases, **updating the already managed profile in place** is better than creating a new row. Adding flush here only makes sense when requirements and the schema genuinely demand execution ordering; do not call flush unconditionally in every operation.

## 7. `@OneToOne` and Database Uniqueness Constraints

What makes a relationship different from `@ManyToOne`? With a direct foreign key, the decisive factor in the database is that **no two owner rows point to the same referenced row**.

### 7.1. A Non-Unique FK Only Guarantees Many-to-One

```sql
CREATE TABLE account_profiles (
    id         BIGINT PRIMARY KEY,
    account_id BIGINT NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(id)
);
```

This schema allows:

```text
profile 201 -> account 10
profile 202 -> account 10
```

It represents **many profiles for one account**, even though Java has `@OneToOne`. To have a true one-to-one relationship, add uniqueness:

```sql
ALTER TABLE account_profiles
ADD CONSTRAINT uq_profile_account UNIQUE (account_id);
```

You cannot rely on annotation syntax alone to assume an existing database has had its schema updated; when using manual migrations, you must declare the constraint.

### 7.2. `optional = false` and `nullable = false`

These two declarations often appear together, but they do not have the same scope:

```java
@OneToOne(optional = false)
@JoinColumn(name = "account_id", nullable = false, unique = true)
private Account account;
```

- `optional = false` expresses that the association is mandatory in the JPA model.
- `nullable = false` describes non-nullability of the join column when generating the schema.
- `unique = true` describes the requirement that no two owners reference the same account.
- Database `NOT NULL`, `UNIQUE`, and `FOREIGN KEY` constraints are the final enforcement layer, including for SQL scripts outside JPA.

When an account can exist without a profile, `Account.profile` on the inverse side can be null; this **does not contradict** `AccountProfile.account` being mandatory on the owning side. These are two different statements: "a profile always has an account" and "an account always has a profile."

### 7.3. Optional Relationships and NULL Values

In some DBMSs, a unique constraint allows multiple rows with `NULL` in the FK column; how `NULL` is handled differs across databases. If the relationship owner is allowed to lack a target, review the semantics of `UNIQUE` and nullability in your specific schema.

Do not apply the exact same schema across every database without checking uniqueness requirements for `NULL` values.

## 8. When to Choose `Account` as the Owning Side?

The "dependent" side does not always have to contain the foreign key. If the schema stores `accounts.profile_id`, the mapping must reflect it accurately:

```java
// Account: owning side, accounts table has profile_id column.
@Entity
public class Account {
    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "profile_id", unique = true)
    private AccountProfile profile;

    protected Account() {}
}
```

```java
// AccountProfile: inverse side.
@Entity
public class AccountProfile {
    @Id
    private Long id;

    @OneToOne(mappedBy = "profile")
    private Account account;

    protected AccountProfile() {}
}
```

In this approach:

- The database has foreign key `accounts.profile_id` referencing `account_profiles.id`.
- `Account.profile` manages the FK value because it is the owning side.
- `AccountProfile.account` is the inverse side with `mappedBy = "profile"`.
- The foreign key has `UNIQUE` to prevent two accounts from pointing to the same profile.

Choose this option when it aligns with the database and defined lifecycle. If an account can exist before its profile, a nullable `profile_id` can be useful. If a profile must always have an account and must not exist independently, placing the FK on profile or using a shared primary key usually expresses the constraint more clearly.

### The Problem When Making Both Sides Mandatory

If both `accounts.profile_id NOT NULL` and `account_profiles.account_id NOT NULL` coexist, the two tables can form a circular foreign key dependency that complicates inserts (especially when constraints are not deferred). This is usually a sign that **two unnecessary FKs** were modeled for a single bidirectional relationship. Prefer one consistent FK source, or consider a shared primary key if semantically accurate.

## 9. Shared Primary Key: Dependent Side Owning with `@MapsId`

A very common variation of one-to-one is the **shared primary key**: the dependent entity's primary key is simultaneously a foreign key to the principal entity.

Example:

```text
accounts
  id BIGINT PRIMARY KEY

account_profiles
  account_id BIGINT PRIMARY KEY,
  FOREIGN KEY(account_id) REFERENCES accounts(id)
```

There is no independent `account_profiles.id` and no two separate key values. Each profile uses the same ID as its account.

### 9.1. Mapping with `@MapsId`

Account side:

```java
@Entity
public class Account {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(
        mappedBy = "account",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private AccountProfile profile;

    protected Account() {}

    // Constructors, getters, helpers...
}
```

Profile side:

```java
@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    @Column(name = "account_id")
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId
    @JoinColumn(name = "account_id", nullable = false)
    private Account account;

    private String displayName;

    protected AccountProfile() {}

    public AccountProfile(Account account, String displayName) {
        if (account == null) {
            throw new IllegalArgumentException("Account required");
        }
        this.account = account;
        this.displayName = displayName;
    }
}
```

`@MapsId` tells the provider that **`AccountProfile.id` is derived from `Account.id` through the `account` association**. The owning side remains `AccountProfile.account`; the inverse side is `Account.profile` with `mappedBy`.

### 9.2. Shared PK Schema

```sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    username VARCHAR(100) NOT NULL
);

CREATE TABLE account_profiles (
    account_id   BIGINT PRIMARY KEY,
    display_name VARCHAR(200),
    CONSTRAINT fk_profile_account
        FOREIGN KEY (account_id) REFERENCES accounts(id)
);
```

Because `account_id` is both PK and FK, the primary key constraint itself already guarantees uniqueness and non-nullability. There is no need to add a redundant `UNIQUE(account_id)`. The profile should also not have its own `@GeneratedValue`: its ID comes from the account.

### 9.3. Why Is Shared PK Worth Considering?

Advantages:

- Expresses a strong dependent relationship and one-to-one at the schema level.
- Eliminates having both `profile.id` and an independent `account_id` to represent the same link.
- Natural uniqueness via the PK and existence check via the FK.
- Looking up a profile by account ID becomes direct.

Trade-offs:

- Difficult to detach a profile from an account or transfer it to another account without changing the primary key.
- Unsuitable if profile needs an independent identity or lifecycle.
- Requires care so the account is created before the provider needs its ID.
- Cannot use a separate ID generator on profile.

### 9.4. `@MapsId` vs. `mappedBy`

These two annotations have easily confused names, yet solve two different problems:

| Annotation | Where Is It Placed? | Meaning |
|---|---|---|
| `mappedBy = "account"` | Inverse side `Account.profile` | States that the relationship mapping is owned by `AccountProfile.account` |
| `@MapsId` | Owning association `AccountProfile.account` | States that the profile's primary key is derived from the account's ID |

They can be used together in a shared primary key one-to-one. `mappedBy` does not generate keys; `@MapsId` does not automatically create bidirectional references in Java.

## 10. One-to-One via a Join Table

Some legacy schemas or special models store the relationship in a third table:

```text
accounts(id PK)
account_profiles(id PK)
account_profile_links(account_id UNIQUE, profile_id UNIQUE)
```

In this case, the owning side can use `@JoinTable`:

```java
// Account: owning side.
@OneToOne
@JoinTable(
    name = "account_profile_links",
    joinColumns = @JoinColumn(name = "account_id", unique = true),
    inverseJoinColumns = @JoinColumn(name = "profile_id", unique = true)
)
private AccountProfile profile;
```

```java
// AccountProfile: inverse side.
@OneToOne(mappedBy = "profile")
private Account account;
```

In this case, the owning side is the side defining the **join table**, not necessarily a class whose own entity table directly holds an FK column. Both join table columns must be constrained appropriately to preserve one-to-one cardinality.

A join table model introduces an extra table and may require additional JOINs when querying. Use it when the schema or business demands it; for simple relationships, a direct foreign key or shared primary key is usually easier to manage.

## 11. Lazy Loading: Differences Between the Owning and Inverse Sides

`@OneToOne` defaults to **`FetchType.EAGER`** in JPA. To defer loading data, the application can request `LAZY`:

```java
// Owning side
@OneToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "account_id", unique = true)
private Account account;
```

```java
// Inverse side
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountProfile profile;
```

However, in JPA, `LAZY` on to-one relationships is a **hint to the provider**. The provider may need to issue a query to decide whether the inverse side has a linked entity, especially when the FK resides in the table on the opposite side. Consequently, some Hibernate or EclipseLink versions/configurations may emit extra queries even when the inverse side declares `LAZY`. Bytecode enhancement, proxies, and shared primary key styles can influence this.

### Why Is the Owning Side Sometimes Easier to Lazy-Load?

When loading `AccountProfile`, its row already contains `account_id`. The provider knows the related account's ID without necessarily querying the `accounts` table right away; it can supply a proxy for the account when mechanisms allow.

When loading `Account` in a model where the FK sits in `account_profiles`, the `accounts` row does not indicate whether a profile exists. To accurately return `null` or a proxy object, the provider may need to check the profile table.

This **does not automatically make the owning side faster in every situation**. Choosing where to place the FK also depends on schema, lifecycle, and constraints. Once the model is finalized, inspect actual SQL and choose an appropriate fetch strategy.

### N+1 Queries on the Inverse Side

Suppose you fetch 100 accounts and call `getProfile()` for each account:

```java
List<Account> accounts = em.createQuery(
        "select a from Account a",
        Account.class)
    .getResultList();

for (Account account : accounts) {
    AccountProfile profile = account.getProfile();
    // ...
}
```

The provider may issue many additional queries if the profiles are not yet loaded. If the business requires reading profiles along with accounts, you can use a JPQL fetch join:

```java
List<Account> accounts = em.createQuery(
        "select a from Account a " +
        "left join fetch a.profile",
        Account.class)
    .getResultList();
```

`LEFT JOIN FETCH` preserves accounts that have no profile. If `INNER JOIN FETCH` is used, accounts without profiles may be excluded from the results.

Note: how associations are fetched can change SQL, result set size, and performance; with multiple different collection relationships, consider pagination, DTO projections, or appropriate entity graphs.

## 12. Owning Side and SQL Ordering During Flush

A transaction may need to execute multiple `INSERT` and `DELETE` statements. With an FK from profile to account:

```text
Persist Account + AccountProfile
  1. Must have a valid account row
  2. Profile row references account_id

Delete Account + AccountProfile
  1. Must resolve the profile row referencing account
  2. Then delete the account row (if FK does not cascade in DB)
```

Providers generally order SQL to satisfy database constraints, but actual flush order also depends on key generation strategy, batching, provider, and dependency graphs. The `mappedBy` annotation **is not an SQL ordering directive**. Cascade also does not guarantee all constraints will resolve automatically if the object graph or schema is designed inconsistently.

### `flush()` vs. `commit()`

`em.flush()` asks to synchronize persistence context state to the database within the transaction. `commit()` finalizes the transaction. When handling a one-to-one with a unique FK, `flush` is sometimes helpful to force a `DELETE` or `UPDATE` to run before creating a new link; yet the transaction can still roll back.

Do not resolve unique constraint errors by "calling commit early" if the business requires atomicity; instead, review the operation design and synchronization order.

### Two Concurrent Transactions Attaching a Profile to the Same Account

Suppose T1 and T2 both check that an account has no profile, and then both create `AccountProfile(account)`. Both can pass the in-memory check and attempt to INSERT. Ultimately, the database `UNIQUE(account_id)` permits at most one row.

This illustrates why **the unique constraint remains mandatory**, even when the application has a helper checking `account.getProfile() == null`. For workflows needing better coordination, use optimistic locking, pessimistic locking, or retry/handling on constraint violation per transaction policy.

## 13. Rules for Choosing the Owning Side in Practical Scenarios

### 13.1. Account and Profile

**Context:** profile is supplementary information that exists only when an account exists; an account may not yet have a profile.

Suggested approach:

- `account_profiles.account_id` is an FK, `NOT NULL UNIQUE`.
- `AccountProfile.account` is the owning side.
- `Account.profile` declares `mappedBy = "account"`.
- If profile lives strictly with account, cascading from account to profile may fit.

This model avoids adding nullable columns to the `accounts` table and expresses the dependency directly in the schema.

### 13.2. Employee and ParkingSpace

**Context:** each employee may be assigned a parking space; a parking space cannot be assigned to multiple employees at once, but parking spaces can exist before employees.

If the `employees` table holds `parking_space_id`:

```java
// Employee owns the relationship because the FK resides in employees.
@OneToOne
@JoinColumn(name = "parking_space_id", unique = true)
private ParkingSpace parkingSpace;
```

```java
// ParkingSpace is the inverse side.
@OneToOne(mappedBy = "parkingSpace")
private Employee employee;
```

Here, `ParkingSpace` has an independent lifecycle; do not configure `CascadeType.REMOVE` from employee to parking space, because leaving a job does not mean deleting the parking space from the system.

### 13.3. Order and PaymentDetail

**Context:** an order has at most one payment detail record in a confirmed design. If the payment detail must use the same ID as the order, a shared primary key can be used:

```java
// PaymentDetail: owning side.
@Id
private Long id;

@OneToOne(optional = false)
@MapsId
@JoinColumn(name = "id")
private PurchaseOrder order;
```

```java
// PurchaseOrder: inverse side.
@OneToOne(mappedBy = "order")
private PaymentDetail paymentDetail;
```

However, in practice an order might have **multiple payments, multiple attempts, or refunds**. In that case, one-to-one may be the wrong cardinality; design `@OneToMany` or separate transaction entities instead. Do not let the name "PaymentDetail" dictate the mapping over business rules.

### 13.4. Existing Schema with the FK in the Opposite Direction

When working with a legacy database, changing the owning side in Java without changing the FK column breaks the mapping. There are two clear options:

1. Keep the schema's foreign key placement and map the owning side accordingly, even if the owning class is not the aggregate root.
2. Change the schema via a controlled migration, then update entity mappings, data, and constraints.

You cannot simply swap `mappedBy` between two fields and expect table data to move from `account_profiles.account_id` to `accounts.profile_id`.

## 14. Common Mistakes and How to Spot Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Provider reports invalid `mappedBy` | Value of `mappedBy` is not the association field/property name on the owning side | Verify the exact Java name |
| Two FK columns or two relationships appear in schema | Both sides declare independent owning mappings | Pick one owning side; the other uses `mappedBy` |
| `account.getProfile()` has a value in RAM but DB doesn't save FK | Code only updated the inverse side | Sync both the owning field `profile.account` and inverse |
| `NOT NULL` violation on FK | Owning association was not set or set in wrong order | Establish link via helper, persist the right entity |
| `UNIQUE(account_id)` violation | Two profiles point to one account, or replace order of old/new profile causes conflict | Check business rules, handle replacement, transaction, and constraints |
| Two accounts attach to the same profile | Missing unique constraint in DB or wrong schema | Add `UNIQUE` to FK, verify mapping |
| Persisting account doesn't create profile | Missing `CascadeType.PERSIST` when intending to save via account | Declare appropriate cascade or persist profile explicitly |
| Deleting account fails due to profile FK | Remove cascade / DB delete policy does not align | Choose explicit delete lifecycle, ensure referential integrity |
| Removing profile via `account.profile = null` leaves row intact | Neither `orphanRemoval` nor explicit remove was used | Choose orphanRemoval or remove profile explicitly |
| `LAZY` on inverse side still runs extra queries | Provider must check whether linked entity exists | Inspect SQL, enhancement, entity graph/fetch join |
| `@MapsId` yet profile ID is generated independently | Incorrect shared primary key design | Remove generator on dependent side and take key from principal |
| Data inconsistency after replacing profile | Only one direction of object graph updated, or FK on wrong side | Use helper to keep both sides synchronized |

### Mistake 1: `mappedBy` Pointing to a Column Name

```java
// Wrong:
@OneToOne(mappedBy = "account_id")
private AccountProfile profile;

// Right if owning side has field 'account':
@OneToOne(mappedBy = "account")
private AccountProfile profile;
```

### Mistake 2: Placing `@JoinColumn` on the Inverse Side

```java
// Inconsistent:
@OneToOne(mappedBy = "account")
@JoinColumn(name = "profile_id")
private AccountProfile profile;
```

The inverse side already states that the mapping is declared on `AccountProfile.account`; adding `@JoinColumn` here creates a contradiction over relationship ownership.

### Mistake 3: Missing Unique Constraint

```java
@OneToOne
@JoinColumn(name = "account_id")
private Account account;
```

The `@OneToOne` annotation conveys JPA semantics, but when using an existing schema, verify that `account_id` actually has a unique constraint. Without it, the database could hold multiple profiles for one account, leading to runtime situations incompatible with the cardinality.

### Mistake 4: Updating Only the Inverse Side

```java
// Illustration of the bug:
account.profile = profile; // profile.account is still null.
```

The right way is setting both directions:

```java
account.attachProfile(profile); // Updates account.profile and profile.account.
```

### Mistake 5: Treating Cascade as Ownership Definition

```java
@OneToOne(mappedBy = "account", cascade = CascadeType.ALL)
private AccountProfile profile;
```

Account is still the **inverse side** because of `mappedBy`. Cascade can propagate persistence actions from account to profile, but it does not move `@JoinColumn` from the profile table to the account table.

### Mistake 6: Changing the Key Directly When Using Shared PK

With `@MapsId`, changing `profile.account` after the profile is persistent can amount to changing the profile's primary key. JPA does not guarantee portable support for changing the identifier of an already saved entity. If the relationship needs frequent owner changes, consider an independent primary key and a unique FK instead of a shared primary key.

## 15. Migrating the Owning Side When Changing the Schema

Suppose an older version had `accounts.profile_id`, but the new design wants to move to `account_profiles.account_id`. This is a **relational data change**, not a simple annotation edit.

An outline roadmap:

1. **Assess current cardinality and data:** find records without profiles, shared profiles, invalid FKs, or duplicates.
2. **Add the new column** `account_profiles.account_id` and needed indexes according to migration capabilities.
3. **Backfill** link information by copying `accounts.id` from the old FK data. If multiple accounts point to the same profile, resolve them before applying the new `UNIQUE` constraint.
4. **Apply FK and uniqueness constraints** matching the model, handling `NULL` per business rules.
5. **Update JPA mappings:** `AccountProfile.account` becomes owning with `@JoinColumn(name = "account_id")`; `Account.profile` uses `mappedBy = "account"`.
6. **Coordinate deployment** so old and new application versions do not concurrently write conflicting sources of truth; if rolling deployment is required, design a compatibility phase with controlled dual-sync in database/application.
7. **Drop the old FK column** after confirming all applications use the new schema and data has been migrated properly.

In production environments, do not rely on `hibernate.hbm2ddl.auto=update` or simple auto-DDL tools to handle complex FK migrations without a migration plan. Data state and multi-version deployment compatibility are the hardest parts.

### When Should You Not Migrate the Owning Side?

If the existing schema already accurately reflects the relationship, has no performance or consistency issues, and the application merely wants to tweak source code structure for "readability," a migration may not deliver enough benefit. In JPA, the owning side is a mapping detail; an aggregate root does not have to sit on the owning side.

## 16. Practice Exercises: Choosing the Owning Side Before Coding

### Exercise A: Customer and LoyaltyCard

Requirements:

- Each customer has at most one loyalty card.
- A card must belong to a customer.
- A customer can be created before a card.
- A card cannot be transferred to another customer after issuance.

Propose a schema and mapping.

**Suggested explanation:** `loyalty_cards.customer_id NOT NULL UNIQUE` is a fitting choice. `LoyaltyCard.customer` is the owning side with `@JoinColumn`; `Customer.loyaltyCard` is the inverse side with `mappedBy = "customer"`. If the card shares the customer's ID and has no separate identity, `@MapsId` can be considered.

### Exercise B: Employee and ParkingSpace

Requirements:

- Parking spaces exist independently of employees.
- An employee may be assigned a spot.
- Two employees cannot hold the same spot at the same time.
- Deleting an employee must not delete the parking spot.

**Suggested explanation:** With `employees.parking_space_id` as a nullable unique FK, the owning side is `Employee.parkingSpace`. `ParkingSpace.employee` uses `mappedBy = "parkingSpace"`. Do not use remove cascade toward `ParkingSpace` just because it is a one-to-one relationship.

### Exercise C: Account and AccountSettings Using Shared PK

Requirements:

```text
accounts(id PK, email)
account_settings(account_id PK/FK -> accounts.id, theme)
```

Design:

1. `Account` has an independently generated `@Id`.
2. `AccountSettings` has `@Id Long id`, `@OneToOne @MapsId @JoinColumn(name = "account_id")`.
3. `Account.settings` uses `@OneToOne(mappedBy = "account")`.
4. The helper creating settings must update both `account.settings` and `settings.account`.
5. Decide which cascades fit and the deletion rule when an account is deleted.

### Exercise D: Find the Bug in a Bidirectional Relationship

```java
class User {
    @OneToOne
    @JoinColumn(name = "profile_id")
    private Profile profile;
}

class Profile {
    @OneToOne
    @JoinColumn(name = "user_id")
    private User user;
}
```

**Question:** Is this truly a single unified bidirectional association?

**Explanation:** Not yet. The two fields own two different FKs. Decide which FK is the source of truth for the relationship, keep `@JoinColumn` on the owning side, and use `mappedBy` on the other side. Also ensure a unique constraint on the FK and write helpers synchronizing both references.

## 17. Self-Check Questions

**1. What characterizes the owning side in an FK-based one-to-one relationship?**

Usually the side whose table holds the foreign key and declares `@JoinColumn`, without `mappedBy`. The inverse side declares `mappedBy`.

**2. Does `mappedBy = "account"` point to the `account_id` column name or the `account` field?**

It points to the **Java property name** of the association on the owning side, which is `AccountProfile.account` in the example.

**3. Can `CascadeType.ALL` be placed on the inverse side?**

Yes, when appropriate for the lifecycle. Cascade coordinates persistence actions; it does not decide which side owns the FK.

**4. If only `Account.profile` is assigned, is the database guaranteed to save `account_profiles.account_id`?**

No. The owning side `AccountProfile.account` must be set properly; code should synchronize both directions of the object graph.

**5. Does one-to-one require `UNIQUE` on the foreign key?**

With a direct FK, an appropriate uniqueness constraint is required so the database does not allow two owner rows to point to one target. With a shared PK, the primary key itself guarantees uniqueness.

**6. If a profile must have an account, must an account necessarily have a profile?**

No. `AccountProfile.account` can be `optional = false` and the FK `NOT NULL`, while `Account.profile` remains nullable/optional.

**7. In a shared primary key using `@MapsId`, which side is the owning side?**

Typically the dependent entity side with `@OneToOne @MapsId @JoinColumn`, such as `AccountProfile.account`. The `Account.profile` side uses `mappedBy`.

**8. How do `@MapsId` and `mappedBy` differ?**

`@MapsId` specifies that the dependent's ID is derived from the association; `mappedBy` identifies the inverse side of the same bidirectional relationship.

**9. Why might `FetchType.LAZY` on an inverse one-to-one fail to defer queries?**

Because the inverse row may not contain a foreign key indicating whether the target exists; the provider sometimes needs an extra query or enhancement techniques.

**10. If moving the FK from profile to account, is changing annotations alone enough?**

No. You must alter the schema/migration, migrate data, and apply FK/unique constraints in the new direction.

**11. Can `@JoinTable` be used for a bidirectional one-to-one?**

Yes. The owning side defines `@JoinTable`, and the other side uses `mappedBy`. Constraints on the join table are required to maintain one-to-one cardinality.

**12. Why should you avoid `CascadeType.REMOVE` from Employee to ParkingSpace?**

Because parking space is a resource with an independent lifecycle; deleting an employee does not mean deleting that resource.

## 18. Summary of Decision Principles

When designing a bidirectional one-to-one relationship, start from **business rules and relational schema**:

1. Decide which table holds the foreign key (or whether to use a shared primary key/join table).
2. Place `@OneToOne` with `@JoinColumn`/`@JoinTable` and appropriate constraints on the **owning side**.
3. Place `@OneToOne(mappedBy = "owningPropertyName")` on the **inverse side**.
4. Ensure uniqueness, nullability, and foreign-key constraints in the database reflect true cardinality.
5. Use helper methods to update **both directions in Java**, since JPA does not automatically keep the object graph consistent.
6. Determine cascade and `orphanRemoval` based on **business lifecycle**, independent of choosing the owning side.
7. Evaluate fetching, transactions, concurrency, and migrations according to the actual schema/provider.

**Key point to remember:** In JPA, the owning side is the side responsible for **persisting the relationship link**, while the inverse side provides **reverse navigation**. For a bidirectional one-to-one, choosing the right owning side at design time prevents competing foreign keys, ensures the right column gets updated, maintains cardinality, and keeps the Java model aligned with relational data.
